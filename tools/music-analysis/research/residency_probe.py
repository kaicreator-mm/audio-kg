"""Candidate bounded Whisper residency experiment. No production change.
Prepare is CPU-only. Run requires separately admitted exact plan and review.
"""
import argparse,array,fcntl,hashlib,json,math,os,pathlib,shutil,subprocess,sys,tempfile,time,wave
from datetime import datetime
from zoneinfo import ZoneInfo
P=pathlib.Path
ROOT_NAME='audio-kg-full-two-r10'
PROFILE='f23139e8420984b7ac834d481376a3b7369f15a86108c23a001f56a13f3aaab4'
MANIFEST='9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa'
RECEIPT='8960ce3107a4ab496175c819f958767f1a1efa7e61d5696900c5f76f02c73b6d'
WORKERS='7537618b9e4d4901c02a7db289c76ae5a0189daec975b6796d3b7fb2f5eaae2e'
VERIFIER='42ce5ede4296c6efc5a99704cd5012b0f87436f9baec1b53acaef89fcd49aed5'
def require(x,msg):
    if not x:raise ValueError(msg)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _stream(f)
def _stream(f):
    h=hashlib.sha256()
    for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def save(p,x):
    with p.open('x') as f:json.dump(x,f,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    return sha(p)
def paths(root):
    return root/'operator/whisper-boundary-196/pipelines/music-analysis',root/'pipelines/myanmar-vocal-asr-pilot'
def verify_assets(root):
    s,g=paths(root)
    for p,h in ((root/'profile.private.json',PROFILE),(s/'SHA256SUMS',MANIFEST),(s/'workers.py',WORKERS),(g/'gpu_pipeline.py',VERIFIER),(g/'model-receipt.json',RECEIPT)):
        require(sha(p)==h,'pinned environment drift')
    subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=s,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True,timeout=30)
    return s,g
def prepare(root,out):
    s,g=verify_assets(root)
    require(out.parent.is_dir() and out.parent.stat().st_mode&0o077==0 and not out.exists(),'fresh private output')
    out.mkdir(mode=0o700)
    inputs=[]
    for i,hz in enumerate((220,330)):
        p=out/('synthetic-'+str(i)+'.wav')
        x=array.array('h',(round(3500*math.sin(2*math.pi*hz*j/16000)*(.5+.5*math.sin(2*math.pi*3*j/16000))) for j in range(16000*4)))
        if sys.byteorder!='little':x.byteswap()
        with wave.open(str(p),'wb') as w:w.setparams((1,2,16000,len(x),'NONE',''));w.writeframes(x.tobytes())
        inputs.append({'file':p.name,'sha256':sha(p),'frames':64000})
    plan={'format':'whisper-residency-experiment/1','status':'PREPARED_NOT_EXECUTION_ADMISSION','script_sha256':sha(P(__file__)),'runtime_manifest_sha256':MANIFEST,'profile_sha256':PROFILE,'model_receipt_sha256':RECEIPT,'workers_sha256':WORKERS,'verifier_sha256':VERIFIER,'inputs':inputs,'language':'my','rounds':[['isolated','resident'],['resident','isolated']],'max_gpu_processes':1,'max_inference_calls':8,'max_child_seconds':300,'synthetic_only':True,'exact_output_required':True,'acceptedClaims':0}
    print('PLAN_SHA256',save(out/'plan.private.json',plan))
def plan_load(root,d,h):
    p=d/'plan.private.json';require(sha(p)==h,'plan pin');x=json.loads(p.read_text())
    require(x['format']=='whisper-residency-experiment/1' and x['status']=='PREPARED_NOT_EXECUTION_ADMISSION' and x['script_sha256']==sha(P(__file__)) and x['runtime_manifest_sha256']==MANIFEST and x['profile_sha256']==PROFILE and x['model_receipt_sha256']==RECEIPT and x['workers_sha256']==WORKERS and x['verifier_sha256']==VERIFIER,'plan identity')
    require(x['synthetic_only'] is True and x['exact_output_required'] is True and x['acceptedClaims']==0 and x['language']=='my' and x['rounds']==[['isolated','resident'],['resident','isolated']] and x['max_gpu_processes']==1 and x['max_inference_calls']==8 and x['max_child_seconds']==300,'plan bounds')
    require(len(x['inputs'])==2 and [a['file'] for a in x['inputs']]==['synthetic-0.wav','synthetic-1.wav'],'exact inputs')
    for a in x['inputs']:
        f=d/a['file'];require(not f.is_symlink() and sha(f)==a['sha256'] and a['frames']==64000,'synthetic input')
        with wave.open(str(f),'rb') as w:require((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,16000,64000),'input format')
    return x
def authority(p,h,plan_sha):
    require(p.is_file() and sha(p)==h,'review pin')
    x=json.loads(p.read_text())
    require(x['decision']=='ADMIT_SYNTHETIC_WHISPER_RESIDENCY_ONLY' and x['plan_sha256']==plan_sha and x['script_sha256']==sha(P(__file__)) and x['issue_comment_id']>0,'exact admission')
def child(root,d,h,indices,out,review,review_sha):
    x=plan_load(root,d,h);authority(review,review_sha,h)
    require(indices in ([0],[1],[0,1]),'bounded child')
    s,g=verify_assets(root);sys.path[:0]=[str(s),str(g)]
    from gpu_pipeline import verify_models
    from workers import check_gpu
    t=time.perf_counter_ns();verify_models(g);verified=time.perf_counter_ns()-t
    torch=check_gpu();import whisper
    torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats()
    t=time.perf_counter_ns();model=whisper.load_model(str(g/'models/large-v3.pt'),device='cuda');torch.cuda.synchronize();load=time.perf_counter_ns()-t
    results=[]
    for i in indices:
        a=x['inputs'][i];p=d/a['file'];require(sha(p)==a['sha256'],'input drift')
        torch.cuda.synchronize();t=time.perf_counter_ns()
        y=model.transcribe(str(p),language='my',task='transcribe',fp16=True,temperature=0.0,condition_on_previous_text=False,verbose=None,word_timestamps=False)
        torch.cuda.synchronize();elapsed=time.perf_counter_ns()-t
        raw={'language':y['language'],'segments':[{k:z[k] for k in ('start','end','text','avg_logprob','no_speech_prob','compression_ratio')} for z in y['segments']]}
        require(raw['language']=='my' and len(raw['segments'])<=1000,'output shape')
        for z in raw['segments']:
            require(isinstance(z['text'],str) and all(math.isfinite(float(z[k])) for k in ('start','end','avg_logprob','no_speech_prob','compression_ratio')) and 0<=z['start']<=z['end'] and 0<=z['no_speech_prob']<=1,'raw diagnostic')
        b=json.dumps(raw,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
        results.append({'index':i,'input_sha256':a['sha256'],'raw_output_sha256':hashlib.sha256(b).hexdigest(),'infer_ns':elapsed})
    save(out,{'indices':indices,'verify_ns':verified,'load_ns':load,'peak_allocated_bytes':torch.cuda.max_memory_allocated(),'peak_reserved_bytes':torch.cuda.max_memory_reserved(),'results':results})
def run(root,d,h,review,review_sha,day):
    x=plan_load(root,d,h);authority(review,review_sha,h)
    s,g=verify_assets(root);sys.path.insert(0,str(s));import unified as u
    profile=json.loads((root/'profile.private.json').read_text())
    def guard():
        require(datetime.now(ZoneInfo(profile['timezone'])).date().isoformat()==day,'day drift')
        require(shutil.disk_usage(root).free>=12*1024**3,'disk')
        authority(review,review_sha,h);plan_load(root,d,h)
        u.gpu_stage_guard(root,day,profile)
    final=d/'residency-result.private.json';require(not final.exists(),'fresh result')
    with (root/'manual-full.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);guard()
        with tempfile.TemporaryDirectory(dir=d,prefix='synthetic-residency-') as td:
            results=[];baseline={}
            for rnd,order in enumerate(x['rounds']):
                for arm in order:
                    start=time.perf_counter_ns();parts=[]
                    for j,indices in enumerate(([0],[1]) if arm=='isolated' else ([0,1],)):
                        guard();o=P(td)/f'{rnd}-{arm}-{j}.json'
                        subprocess.run([str(g/'venv/bin/python'),'-B',str(P(__file__).resolve()),'child','--root',str(root),'--dir',str(d),'--plan-sha',h,'--review',str(review),'--review-sha',review_sha,'--indices',','.join(map(str,indices)),'--out',str(o)],check=True,timeout=300,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                        part=json.loads(o.read_text());require(part['indices']==indices and [v['index'] for v in part['results']]==indices,'child output')
                        for v in part['results']:
                            i=v['index'];require(v['input_sha256']==x['inputs'][i]['sha256'],'output input binding')
                            key=v['raw_output_sha256'];require(baseline.setdefault(i,key)==key,'raw decoder output changed')
                        parts.append(part)
                    results.append({'round':rnd,'arm':arm,'wall_ns':time.perf_counter_ns()-start,'children':parts})
            guard();require(len(results)==4 and len(baseline)==2,'completion')
            print('RESULT_SHA256',save(final,{'status':'SYNTHETIC_ONLY_EXACT_RAW_OUTPUT_MATCH','plan_sha256':h,'review_sha256':review_sha,'results':results,'acceptedClaims':0,'quality_validated':False}))
def main():
    os.umask(0o077);p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','verify','run','child']);p.add_argument('--root',type=P,required=True);p.add_argument('--dir',type=P,required=True);p.add_argument('--plan-sha');p.add_argument('--review',type=P);p.add_argument('--review-sha');p.add_argument('--date');p.add_argument('--indices');p.add_argument('--out',type=P);a=p.parse_args()
    if a.mode=='prepare':prepare(a.root,a.dir)
    elif a.mode=='verify':plan_load(a.root,a.dir,a.plan_sha);verify_assets(a.root);print('OFFLINE_PLAN_VERIFIED')
    elif a.mode=='child':child(a.root,a.dir,a.plan_sha,list(map(int,a.indices.split(','))),a.out,a.review,a.review_sha)
    else:run(a.root,a.dir,a.plan_sha,a.review,a.review_sha,a.date)
if __name__=='__main__':main()
