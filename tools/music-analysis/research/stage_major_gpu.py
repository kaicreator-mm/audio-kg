"""Concrete stage-major GPU child functions, no scheduler or authorization.

Only call inside the separately admitted, externally supervised phase child.
Reuse R19 accepted native Demucs and Omni adapters; Whisper preserves the
original worker's transcribe parameters. No model downloads or CPU fallback.
"""
import pathlib
from stage_major import require,sha,artifact,digest,canonical,STEMS
from stage_major_cpu import write
P=pathlib.Path
def ordered(inputs,role,root):
    require(list(inputs)==['synthetic-a','synthetic-b'],'exact ordered pair')
    out=[]
    for sid,refs in inputs.items():
        require(set(refs)=={role},'phase input roles')
        a=refs[role];p=root/a['path']
        require(artifact(p,role,root)==a,'input artifact drift')
        out.append((sid,p,a['sha256']))
    return out
def demucs_phase(root,work,inputs,model_root,verify,invoke,runtime):
    from demucs_resident import run_native,MODEL
    tracks=ordered(inputs,'separation_input',root)
    require(all(p.stem==sid for sid,p,h in tracks),'native output naming')
    dest=work/'stems'
    r=run_native(model_root,dest,[{'path':str(p),'sha256':h} for sid,p,h in tracks],verify,invoke)
    require(len(r['tracks'])==len(tracks),'native result coverage')
    outputs={}
    for (sid,p,h),row in zip(tracks,r['tracks']):
        require(row['input_sha256']==h,'native source binding')
        outputs[sid]={}
        for stem in STEMS:
            q=dest/MODEL/sid/(stem+'.wav')
            require(sha(q)==row['stems'][stem]['sha256'],'stem drift')
            outputs[sid][stem]=str(q)
    return {'runtime':runtime,'terminal':digest(r),'outputs':outputs}
def omni_phase(root,work,inputs,model_root,receipt,card_sha,target,runtime,verify,load,infer,sf):
    tracks=ordered(inputs,'vocal16',root)
    require(sha(model_root/'asset-cards/local.yaml')==card_sha,'card pin')
    verify(model_root,receipt);model=load(model_root,receipt)
    outputs={}
    for sid,p,h in tracks:
        d=work/sid;d.mkdir(mode=0o700)
        dst=d/'raw.json';payload=infer(model,sf,p,dst,target,h)
        require(sha(p)==h,'vocal input drift')
        outputs[sid]={'asr_omni_raw':write(dst,payload)}
    verify(model_root,receipt);require(sha(model_root/'asset-cards/local.yaml')==card_sha,'card drift')
    return {'runtime':runtime,'terminal':digest({sid:sha(v['asr_omni_raw']) for sid,v in outputs.items()}),'outputs':outputs}
def whisper_raw(model,src,language):
    x=model.transcribe(str(src),language=language,task='transcribe',fp16=True,temperature=0.0,condition_on_previous_text=False,verbose=None,word_timestamps=False)
    return {'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':x['language'],'model':'whisper-large-v3','time_kind':'decoder_segment_candidate','segments':[{k:s[k] for k in ('start','end','text','avg_logprob','no_speech_prob','compression_ratio')} for s in x['segments']]}
def whisper_phase(root,work,inputs,language,runtime,verify,load):
    tracks=ordered(inputs,'vocal16',root)
    verify();model=load();outputs={}
    for sid,p,h in tracks:
        d=work/sid;d.mkdir(mode=0o700)
        z=whisper_raw(model,p,language)
        require(z['language']==language and sha(p)==h,'Whisper source/language drift')
        outputs[sid]={'asr_whisper_raw':write(d/'raw.json',z)}
    verify()
    return {'runtime':runtime,'terminal':digest({sid:sha(v['asr_whisper_raw']) for sid,v in outputs.items()}),'outputs':outputs}
def qualified_whisper(model_root,receipt_sha,producer,worker_sha,verifier_sha):
    import sys
    model_root=P(model_root).resolve();producer=P(producer).resolve()
    require(sha(producer/'workers.py')==worker_sha and sha(model_root/'gpu_pipeline.py')==verifier_sha,'worker/verifier pin')
    sys.path[:0]=[str(producer),str(model_root)]
    import workers,gpu_pipeline
    require(P(workers.__file__).resolve()==producer/'workers.py' and P(gpu_pipeline.__file__).resolve()==model_root/'gpu_pipeline.py','worker import')
    def verify():
        require(sha(model_root/'model-receipt.json')==receipt_sha and sha(producer/'workers.py')==worker_sha and sha(model_root/'gpu_pipeline.py')==verifier_sha,'receipt/code drift')
        gpu_pipeline.verify_models(model_root)
    def load():
        verify();workers.check_gpu()
        import whisper
        return whisper.load_model(str(model_root/'models/large-v3.pt'),device='cuda')
    return verify,load
