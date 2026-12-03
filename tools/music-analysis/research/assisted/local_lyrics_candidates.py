"""Local direct-mix ASR candidate preparation and inference; not reference admission.

Prepare is CPU only. Infer requires separately admitted exact real GPU scope.
No provider API, data transfer, model download or independent accuracy claim.
"""
import argparse,hashlib,json,math,os,pathlib,shutil,subprocess,sys,wave
from assisted_reference import require,valid_value
from resolve_scope import read_pinned,resolve,FREEZE,MANIFEST
P=pathlib.Path
FFMPEG='bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6'
WORKER='7537618b9e4d4901c02a7db289c76ae5a0189daec975b6796d3b7fb2f5eaae2e'
OMNI='f636c98f8f83ce2ed7b3b2f6ce240ca3a2e35511ae04d98f5fd9308231d8fe40'
WHISPER='8960ce3107a4ab496175c819f958767f1a1efa7e61d5696900c5f76f02c73b6d'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def write(p,obj):
    with p.open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def scope_inputs(root,sp,pin):
    b=root/'operator/reference-clips-204';f=root/'operator/research-203/reference-freeze'
    m=read_pinned(b/'blind-manifest.private.json',MANIFEST);fr=read_pinned(f/'receipt.private.json',FREEZE)
    mapping=read_pinned(f/'mapping.private.json',fr['file_sha256']['mapping.private.json'])
    scope=read_pinned(sp,pin);require(scope==resolve(mapping,m,MANIFEST),'scope binding')
    return b,{x['unit']:x for x in m['units']},scope['units']
def pcm(p):
    with wave.open(str(p),'rb') as w:
        require((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,16000,320000,'NONE'),'exact 20s PCM16')
        require(len(w.readframes(320000))==640000,'truncated PCM')
def prepare_inputs(root,scope,pin,out):
    b,rows,units=scope_inputs(root,scope,pin)
    ff=P(shutil.which('ffmpeg')).resolve();require(sha(ff)==FFMPEG,'ffmpeg pin')
    require(out.is_dir() and out.stat().st_mode&0o077==0 and not list(out.iterdir()),'fresh private output')
    items=[]
    for u in units:
        r=rows[u];src=b/'clips'/r['filename'];dst=out/r['filename']
        require(src.is_file() and not src.is_symlink() and src.stat().st_mode&0o077==0 and sha(src)==r['clip_sha256'],'source clip')
        subprocess.run([str(ff),'-hide_banner','-v','error','-nostdin','-xerror','-i',str(src),'-map','0:a:0','-ac','1','-ar','16000','-c:a','pcm_s16le','-n',str(dst)],check=True,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        pcm(dst);items.append(dict(unit=u,clip_sha256=r['clip_sha256'],filename=r['filename'],pcm_sha256=sha(dst)))
    require(sha(ff)==FFMPEG,'ffmpeg drift')
    p=out/'inputs.private.json';write(p,dict(format='assisted-asr-inputs/1',manifest_sha256=MANIFEST,scope_sha256=pin,recipe='ffmpeg pinned mono 16000 PCM16 whole 20s mixed clip',units=items,acceptedClaims=0))
    return {'status':'INPUTS_PREPARED_NOT_INFERRED','clips':32,'inputs_sha256':sha(p),'acceptedClaims':0}
def project(raw):
    require(raw['status']=='UNVERIFIED_SINGING_ASR_CANDIDATE' and isinstance(raw['segments'],list),'candidate result')
    text=[];invalid=False
    for s in raw['segments']:
        a,b=s['start'],s['end'];t=s['text']
        require(isinstance(t,str),'text type')
        if type(a) not in (int,float) or type(b) not in (int,float) or not (math.isfinite(a) and math.isfinite(b) and 0<=a<b<=20.001):invalid=True
        if t.strip():text.append(t.strip())
    value={'state':'TEXT','text':' '.join(text)} if text and not invalid else {'state':'UNINTELLIGIBLE','text':None}
    return valid_value('lyrics',value),('DECODER_BOUNDARY_ABSTENTION' if invalid else 'NO_TEXT_NOT_NO_SINGING' if not text else 'CANDIDATE_TEXT')
def infer(args):
    require(os.environ.get('CUDA_VISIBLE_DEVICES')=='0','one GPU environment')
    root,scope,pin,out=args.root,args.scope,args.scope_pin,args.out
    _,rows,units=scope_inputs(root,scope,pin)
    inputs=read_pinned(args.inputs/'inputs.private.json',args.input_pin)
    require(inputs['format']=='assisted-asr-inputs/1' and inputs['manifest_sha256']==MANIFEST and inputs['scope_sha256']==pin and inputs['acceptedClaims']==0,'input contract')
    require([r['unit'] for r in inputs['units']]==units,'input unit set')
    for r in inputs['units']:
        m=rows[r['unit']];q=args.inputs/r['filename']
        require(r['filename']==m['filename'] and r['clip_sha256']==m['clip_sha256'] and q.is_file() and not q.is_symlink() and q.stat().st_mode&0o077==0 and sha(q)==r['pcm_sha256'],'input bytes');pcm(q)
    require(out.is_dir() and out.stat().st_mode&0o077==0 and not list(out.iterdir()),'fresh output')
    require(sha(args.producer/'workers.py')==WORKER,'worker pin')
    sys.path.insert(0,str(args.producer))
    from workers import check_gpu
    if args.backend=='omni':
        from omni_resident import load_omni,infer as run,verify_assets
        import soundfile as sf
        model=load_omni(args.model_root,OMNI)
        def predict(p,r):return run(model,sf,p,out/'scratch.private.json','mya_Mymr',r['pcm_sha256'],max_seconds=20)
        finish=lambda:verify_assets(args.model_root,OMNI)
        name='omniASR_CTC_1B_v2'
    else:
        require(sha(args.model_root/'model-receipt.json')==WHISPER,'model receipt')
        sys.path.insert(0,str(args.model_root));from gpu_pipeline import verify_models
        verify_models(args.model_root);check_gpu();import whisper
        model=whisper.load_model(str(args.model_root/'models'/'large-v3.pt'),device='cuda')
        def predict(p,r):
            x=model.transcribe(str(p),language='my',task='transcribe',fp16=True,temperature=0.0,condition_on_previous_text=False,verbose=None,word_timestamps=False)
            return {'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':x['language'],'model':'whisper-large-v3','time_kind':'decoder_segment_candidate','segments':[{k:s[k] for k in ('start','end','text','avg_logprob','no_speech_prob','compression_ratio')} for s in x['segments']]}
        def finish():
            require(sha(args.model_root/'model-receipt.json')==WHISPER,'receipt drift');verify_models(args.model_root)
        name='whisper-large-v3'
    results=[];raws=[];from collections import Counter
    counts=Counter()
    for r in inputs['units']:
        p=args.inputs/r['filename'];require(sha(p)==r['pcm_sha256'],'input drift')
        raw=predict(p,r);require(sha(p)==r['pcm_sha256'],'input drift')
        v,status=project(raw);counts[status]+=1
        binding={k:r[k] for k in ('unit','clip_sha256','pcm_sha256')}
        raws.append(binding|{'raw':raw,'projection_status':status})
        results.append({'unit':r['unit'],'clip_sha256':r['clip_sha256'],'value':v})
        print(json.dumps({'completed_clips':len(results),'total':32}),flush=True)
    finish()
    p=out/'raw.private.json';write(p,{'input_pin':args.input_pin,'backend':args.backend,'rows':raws,'acceptedClaims':0})
    q=out/'candidate.private.json';write(q,dict(format='independent-candidate/1',role='lyrics',manifest_sha256=MANIFEST,provider=args.backend,model=name,run_id=args.input_pin[:16],units=results))
    return {'status':'ASR_CANDIDATES_ONLY','backend':args.backend,'clips':len(results),'projection':dict(counts),'raw_sha256':sha(p),'candidate_sha256':sha(q),'acceptedClaims':0}
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','infer']);p.add_argument('--root',type=P,required=True);p.add_argument('--scope',type=P,required=True);p.add_argument('--scope-pin',required=True);p.add_argument('--out',type=P,required=True)
    p.add_argument('--backend',choices=['omni','whisper']);p.add_argument('--inputs',type=P);p.add_argument('--input-pin');p.add_argument('--model-root',type=P);p.add_argument('--producer',type=P);a=p.parse_args()
    if a.action=='prepare':r=prepare_inputs(a.root,a.scope,a.scope_pin,a.out)
    else:
        require(all((a.backend,a.inputs,a.input_pin,a.model_root,a.producer)),'inference arguments');r=infer(a)
    print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()
