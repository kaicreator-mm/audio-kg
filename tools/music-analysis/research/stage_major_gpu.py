"""Concrete stage-major GPU child functions, no scheduler or authorization.

Only call inside the separately admitted, externally supervised phase child.
Reuse R19 accepted native Demucs and Omni adapters; Whisper preserves the
original worker's transcribe parameters. No model downloads or CPU fallback.
R23 adds pass-through timing of model load, inference and verification; the
model calls, parameters and outputs are unchanged. Every phase function keeps
the R20 adapter contract, returning exactly {runtime, terminal, outputs};
timing goes to an optional accumulator. The duration profile only scales the
input caps: the Demucs segment, Omni chunk and Whisper window loops are the
original ones at any duration.
"""
import pathlib,time
from stage_major import require,sha,artifact,digest,STEMS,track_ids_ok
from stage_major_cpu import write,record
P=pathlib.Path
def ordered(inputs,role,root,max_seconds=120,max_bytes=64*1024**2):
    require(track_ids_ok(list(inputs)),'ordered tracks')   # the sealed pair, or one to eleven admitted tracks in order
    out=[]
    for sid,refs in inputs.items():
        require(set(refs)=={role},'phase input roles')
        a=refs[role];p=root/a['path']
        require(artifact(p,role,root,max_seconds,max_bytes)==a,'input artifact drift')
        out.append((sid,p,a['sha256']))
    return out
def timed(fn,*a,**k):
    t=time.perf_counter_ns();z=fn(*a,**k);return z,time.perf_counter_ns()-t
def cuda_peaks():
    """Torch allocator peaks of this process only; never whole-device figures."""
    try:
        import torch
        if not torch.cuda.is_available():return None
        torch.cuda.synchronize()
        return {'max_memory_allocated_bytes':torch.cuda.max_memory_allocated(),'max_memory_reserved_bytes':torch.cuda.max_memory_reserved(),'device_total_memory_bytes':torch.cuda.get_device_properties(0).total_memory}
    except Exception:return None
def demucs_phase(root,work,inputs,model_root,verify,invoke,runtime,timing=None,max_seconds=120,max_bytes=64*1024**2,coordinate_runtime=None):
    from demucs_resident import run_native,MODEL
    tracks=ordered(inputs,'separation_input',root,max_seconds,max_bytes)
    require(all(p.stem==sid for sid,p,h in tracks),'native output naming')
    dest=work/'stems';acc={'verify_ns':0,'model_load_ns':[],'apply_ns':[],'instrumented':False}
    def v():
        _,ns=timed(verify);acc['verify_ns']+=ns
    def i(args):
        try:import demucs.separate as s
        except ImportError:return invoke(args)
        # Pass-through timing of the native single load and per-track apply.
        load,apply=s.get_model_from_args,s.apply_model
        def get(*a,**k):
            z,ns=timed(load,*a,**k);acc['model_load_ns'].append(ns);return z
        def app(*a,**k):
            z,ns=timed(apply,*a,**k);acc['apply_ns'].append(ns);return z
        s.get_model_from_args,s.apply_model=get,app;acc['instrumented']=True
        try:
            if coordinate_runtime is None:invoke(args)
            else:
                from demucs_resident import coordinate_trace
                acc["coordinate_observation"]=coordinate_trace(coordinate_runtime,tracks,invoke,args)
        finally:s.get_model_from_args,s.apply_model=load,apply
    r,native=timed(run_native,model_root,dest,[{'path':str(p),'sha256':h} for sid,p,h in tracks],v,i,max_seconds)
    require(len(r['tracks'])==len(tracks),'native result coverage')
    outputs={}
    for (sid,p,h),row in zip(tracks,r['tracks']):
        require(row['input_sha256']==h,'native source binding')
        outputs[sid]={}
        for stem in STEMS:
            q=dest/MODEL/sid/(stem+'.wav')
            require(sha(q)==row['stems'][stem]['sha256'],'stem drift')
            outputs[sid][stem]=str(q)
    # Bind loader observations to the exact output waveform pins returned
    # by run_native; the outer request/result and supervision remain authoritative.
    coordinate=acc.get("coordinate_observation")
    if coordinate is not None:
        for (sid,p,h),row in zip(tracks,r["tracks"]):
            coordinate["tracks"][sid]["stems"]=row["stems"]
    record(timing,coordinate_observation=coordinate,phase='demucs',tracks=[sid for sid,_,_ in tracks],instrumented=acc['instrumented'],model_load_count=len(acc['model_load_ns']) if acc['instrumented'] else None,model_load_ns=sum(acc['model_load_ns']) if acc['model_load_ns'] else None,apply_ns=acc['apply_ns'],native_call_ns=native,outer_verify_ns=acc['verify_ns'],cuda=cuda_peaks())
    return {'runtime':runtime,'terminal':digest(r),'outputs':outputs}
def omni_phase(root,work,inputs,model_root,receipt,card_sha,target,runtime,verify,load,infer,sf,timing=None,max_seconds=120,max_bytes=64*1024**2):
    tracks=ordered(inputs,'vocal16',root,max_seconds,max_bytes);extra={} if max_seconds==120 else {'max_seconds':max_seconds}   # accepted adapters keep their call shape
    require(sha(model_root/'asset-cards/local.yaml')==card_sha,'card pin')
    _,v1=timed(verify,model_root,receipt);model,load_ns=timed(load,model_root,receipt);outputs={};per=[]
    for sid,p,h in tracks:
        d=work/sid;d.mkdir(mode=0o700)
        dst=d/'raw.json';payload,ns=timed(infer,model,sf,p,dst,target,h,**extra)
        require(sha(p)==h,'vocal input drift')
        outputs[sid]={'asr_omni_raw':write(dst,payload)};per.append({'track':sid,'infer_ns':ns})
    _,v2=timed(verify,model_root,receipt);require(sha(model_root/'asset-cards/local.yaml')==card_sha,'card drift')
    record(timing,phase='omni',tracks=[sid for sid,_,_ in tracks],model_load_count=1,model_load_ns=load_ns,infer_ns=per,verify_ns=v1+v2,cuda=cuda_peaks())
    return {'runtime':runtime,'terminal':digest({sid:sha(v['asr_omni_raw']) for sid,v in outputs.items()}),'outputs':outputs}
def whisper_raw(model,src,language):
    x=model.transcribe(str(src),language=language,task='transcribe',fp16=True,temperature=0.0,condition_on_previous_text=False,verbose=None,word_timestamps=False)
    return {'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':x['language'],'model':'whisper-large-v3','time_kind':'decoder_segment_candidate','segments':[{k:s[k] for k in ('start','end','text','avg_logprob','no_speech_prob','compression_ratio')} for s in x['segments']]}
def whisper_phase(root,work,inputs,language,runtime,verify,load,timing=None,max_seconds=120,max_bytes=64*1024**2):
    tracks=ordered(inputs,'vocal16',root,max_seconds,max_bytes)
    _,v1=timed(verify);model,load_ns=timed(load);outputs={};per=[]
    for sid,p,h in tracks:
        d=work/sid;d.mkdir(mode=0o700)
        z,ns=timed(whisper_raw,model,p,language)
        require(z['language']==language and sha(p)==h,'Whisper source/language drift')
        outputs[sid]={'asr_whisper_raw':write(d/'raw.json',z)};per.append({'track':sid,'infer_ns':ns})
    _,v2=timed(verify)
    record(timing,phase='whisper',tracks=[sid for sid,_,_ in tracks],model_load_count=1,model_load_ns=load_ns,infer_ns=per,verify_ns=v1+v2,cuda=cuda_peaks())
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
