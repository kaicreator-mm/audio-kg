"""R15 research-only resident CPU batch driver, outside the reviewed package.

Reuse interpreter/imports only. Every track still executes the exact
run_track runtime checks, source snapshot, stage publication and verification.
No GPU, parallel writers, warm model, automatic retry or production adoption.
Operator must use a bounded foreground CPU unit and common resource checks.
"""
import argparse,hashlib,json,os,pathlib,re,time
P=pathlib.Path
MAX_TRACKS=8
PINS={'producer_sha256sums','ffmpeg_sha256','ffprobe_sha256'}
STAGES={'acoustic','harmony_structure','production'}
def require(ok,message):
    if not ok:raise ValueError(message)
def digest(p):
    with P(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hash_id(x):return isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) is not None
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':'))
def load_plan(path,expected):
    p=P(path);require(p.is_file() and p.stat().st_size<=65536 and digest(p)==expected,'plan pin')
    def pairs(items):
        d={}
        for k,v in items:require(k not in d,'duplicate key');d[k]=v
        return d
    raw=p.read_bytes();require(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==expected,'plan bytes drift')
    plan=json.loads(raw,object_pairs_hook=pairs)
    require(isinstance(plan,dict) and set(plan)=={'format','profile_sha256','candidate_code','runtime_identity','pins','tracks'} and plan['format']=='resident-cpu-batch/1','plan schema')
    require(hash_id(plan['profile_sha256']) and hash_id(plan['candidate_code']) and hash_id(plan['runtime_identity']),'identity')
    require(isinstance(plan['pins'],dict) and set(plan['pins'])==PINS and all(hash_id(v) for v in plan['pins'].values()),'runtime pins')
    tracks=plan['tracks'];require(isinstance(tracks,list) and 1<=len(tracks)<=MAX_TRACKS,'batch size')
    ids=set();paths=set();contents=set()
    for t in tracks:
        require(isinstance(t,dict) and set(t)=={'source_id','path','sha256'} and isinstance(t['source_id'],str) and re.fullmatch('[A-Za-z0-9_.:-]{1,128}',t['source_id']) and isinstance(t['path'],str) and hash_id(t['sha256']),'track schema')
        p=P(t['path']);require(p.is_absolute() and p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=64*1024**2,'source file')
        require(t['source_id'] not in ids and p.resolve() not in paths and t['sha256'] not in contents,'distinct tracks')
        ids.add(t['source_id']);paths.add(p.resolve());contents.add(t['sha256'])
    return plan
def save(path,x):
    tmp=path.with_suffix('.part')
    with tmp.open('w') as f:f.write(canonical(x));f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def execute(plan,plan_sha,root,run,replay,verify):
    """Injectable orchestration; run/replay use unchanged qualified candidate.
    Single caller, fresh root, no concurrent or automatic resume path.
    """
    root=P(root)
    require(root.parent.is_dir() and root.parent.stat().st_mode&0o077==0 and not root.exists(),'fresh private root')
    root.mkdir(mode=0o700);db=root/'observations.sqlite';receipt=root/'batch-receipt.json'
    started=time.perf_counter_ns()
    result={'format':'resident-cpu-batch-receipt/1','status':'INCOMPLETE','plan_sha256':plan_sha,'requested':len(plan['tracks']),'tracks':[],'acceptedClaims':0}
    save(receipt,result)
    for index,t in enumerate(plan['tracks']):
        try:
            verify()
            p=P(t['path']);require(digest(p)==t['sha256'],'source drift before run')
            track_root=root/f'track-{index:02d}';track_root.mkdir()
            start=time.perf_counter_ns()
            r=run(track_root,db,t)
            row={'source_id':t['source_id'],'source_sha256':t['sha256'],'receipt':r,'pass':False}
            result['tracks'].append(row)
            require(r.get('status')=='DONE' and r.get('source_id')==t['source_id'] and r.get('content_sha256')==t['sha256'] and r.get('code')==plan['candidate_code'] and r.get('runtime')==plan['runtime_identity'],'track identity or failure')
            require(set(r.get('stages',{}))==STAGES and hash_id(r.get('measurement')),'complete stages')
            v=replay(db,t);row['replay']=v
            require(v.get('content_sha256')==t['sha256'] and v.get('context')==r.get('context') and v.get('measurement')==r['measurement'],'replay drift')
            require(set(v.get('stages',{}))==STAGES and all(v['stages'][k]['identity']==r['stages'][k]['identity'] and v['stages'][k]['payload_sha256']==r['stages'][k]['payload_sha256'] for k in STAGES),'stage replay drift')
            verify();require(digest(p)==t['sha256'],'source drift after run')
            row['pass']=True;row['wall_ns']=time.perf_counter_ns()-start
            save(receipt,result)
        except Exception as e:
            result['status']='HOLD_FAILED';result['failed_index']=index;result['error']=type(e).__name__+': '+str(e)[:240]
            result['wall_ns']=time.perf_counter_ns()-started;save(receipt,result);return result
    result['status']='DONE';result['wall_ns']=time.perf_counter_ns()-started;save(receipt,result);return result
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser();a.add_argument('--plan',type=P,required=True);a.add_argument('--plan-sha',required=True);a.add_argument('--profile',type=P,required=True);a.add_argument('--pipeline-dir',type=P,required=True);a.add_argument('--candidate-parent',type=P,required=True);a.add_argument('--root',type=P,required=True);a.add_argument('--day');x=a.parse_args()
    require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','CPU-only environment required')
    plan=load_plan(x.plan,x.plan_sha)
    import sys
    sys.path[:0]=[str(x.pipeline_dir.resolve()),str(x.candidate_parent.resolve())]
    from shared_pipeline import candidate as c
    from shared_pipeline.runtime import Runtime,candidate_code
    require(P(c.__file__).resolve()==x.candidate_parent.resolve()/'shared_pipeline/candidate.py','candidate import path')
    import language_profile as lp
    require(P(lp.__file__).resolve()==x.pipeline_dir.resolve()/'language_profile.py','profile import path')
    def verify():
        require(digest(x.plan)==x.plan_sha and digest(x.profile)==plan['profile_sha256'] and candidate_code()==plan['candidate_code'],'plan/profile/code drift')
    verify();profile=lp.load(x.profile);verify()
    require(Runtime(x.pipeline_dir,plan['pins']).identity==plan['runtime_identity'],'initial runtime identity')
    def run(root,db,t):return c.run_track(root,db,t['source_id'],P(t['path']),t['sha256'],profile,x.day,pipeline_dir=x.pipeline_dir,pins=plan['pins'])
    def replay(db,t):return c.verify_replay(db,t['source_id'],profile,x.day,pipeline_dir=x.pipeline_dir,pins=plan['pins'])
    out=execute(plan,x.plan_sha,x.root,run,replay,verify)
    print(canonical({'status':out['status'],'completed':sum(t['pass'] for t in out['tracks']),'requested':out['requested'],'receipt_sha256':digest(x.root/'batch-receipt.json')}))
    raise SystemExit(0 if out['status']=='DONE' else 2)
if __name__=='__main__':main()
