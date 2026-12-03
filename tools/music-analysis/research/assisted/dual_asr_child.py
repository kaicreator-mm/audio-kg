"""Isolated child entry for the exact sealed #229 GPU deployment."""
import argparse, hashlib, importlib.metadata as md, importlib.util, json, os, pathlib, sys, subprocess
P=pathlib.Path
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with P(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def inventory():return hashlib.sha256(json.dumps(sorted((d.metadata['Name'],d.version) for d in md.distributions()),separators=(',',':')).encode()).hexdigest()
def load(path,pin):
    need(sha(path)==pin,'contract pin');c=json.loads(P(path).read_bytes())
    need(c['format']=='assisted-dual-asr-dispatch/1','contract format')
    return c
def verify(c,backend):
    e=c['environments'][backend]
    need(sys.flags.isolated and sys.dont_write_bytecode,'isolated interpreter')
    need(P(sys.executable)==P(e['python']) and str(P(sys.executable).resolve())==e['resolved_python'] and sha(sys.executable)==e['python_sha256'],'interpreter pin')
    need(sys.version.split()[0]==e['version'] and inventory()==e['packages_sha256'],'package inventory drift')
    paths=[P(c['code_dir']),P(c['producer']),P(e['model_root'])]
    sys.path[:0]=[str(p) for p in paths]
    for name,pin in c['sources'].items():
        p=paths[0]/name;need(p.is_file() and not p.is_symlink() and sha(p)==pin,'sealed source')
    expected={'local_lyrics_candidates':paths[0]/'local_lyrics_candidates.py','assisted_reference':paths[0]/'assisted_reference.py','resolve_scope':paths[0]/'resolve_scope.py','workers':paths[1]/'workers.py','language_profile':paths[1]/'language_profile.py'}
    expected['omni_resident' if backend=='omni' else 'gpu_pipeline']=paths[0]/'omni_resident.py' if backend=='omni' else paths[2]/'gpu_pipeline.py'
    for name,p in expected.items():
        spec=importlib.util.find_spec(name)
        need(spec is not None and P(spec.origin).resolve()==p.resolve(),'module resolution '+name)
    for p,h in c['dependencies'].items():need(sha(p)==h,'dependency pin')
    for line in (paths[1]/'SHA256SUMS').read_text().splitlines():
        h,name=line.split(None,1);need(sha(paths[1]/name.strip())==h,'producer manifest entry')
    need(sha(e['receipt'])==e['receipt_sha256'],'model receipt')
    if backend=='omni':
        from omni_resident import verify_assets
        verify_assets(paths[2],e['receipt_sha256'])
    else:
        from gpu_pipeline import verify_models
        verify_models(paths[2])
    need('torch' not in sys.modules,'GPU import in preflight')
    from local_lyrics_candidates import scope_inputs,pcm
    _,rows,units=scope_inputs(P(c['root']),P(c['scope']),c['scope_sha256'])
    from resolve_scope import read_pinned
    d=read_pinned(P(c['inputs'])/'inputs.private.json',c['input_sha256'])
    need(d['scope_sha256']==c['scope_sha256'] and d['manifest_sha256']==c['manifest_sha256'] and d['acceptedClaims']==0 and [x['unit'] for x in d['units']]==units,'input scope')
    for x in d['units']:
        m=rows[x['unit']];p=P(c['inputs'])/m['filename']
        need(x['filename']==m['filename'] and x['clip_sha256']==m['clip_sha256'] and sha(p)==x['pcm_sha256'],'input pin')
        pcm(p)
    return {'backend':backend,'resolved_modules':list(expected),'input_count':32,'assets_verified':True,'gpu_imported':False}
def actual_limits():
    path=next(x.split(':',2)[2] for x in P('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
    cg=P('/sys/fs/cgroup')/path.lstrip('/')
    vals={x:(cg/x).read_text().strip() for x in ('memory.max','memory.swap.max','pids.max')}
    need(vals=={'memory.max':'12884901888','memory.swap.max':'0','pids.max':'128'},'actual cgroup limits')
    for k,v in {'CUDA_VISIBLE_DEVICES':'0','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_DATASETS_OFFLINE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMBA_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}.items():need(os.environ.get(k)==v,'environment '+k)
    unit=next((x for x in reversed(path.split('/')) if x.startswith('akg-229-') and x.endswith('.service')),None)
    need(unit is not None,'expected supervised service')
    raw=subprocess.run(['systemctl','--user','show',unit,'--property=MemoryMax,MemorySwapMax,TasksMax,RuntimeMaxUSec'],check=True,capture_output=True,text=True,timeout=20).stdout
    props=dict(l.split('=',1) for l in raw.splitlines())
    need(props=={'MemoryMax':'12884901888','MemorySwapMax':'0','TasksMax':'128','RuntimeMaxUSec':'15min'},'systemd unit properties')
    return {'cgroup':vals,'systemd':props}
def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['preflight','infer']);p.add_argument('--contract',type=P,required=True);p.add_argument('--pin',required=True);p.add_argument('--backend',choices=['omni','whisper'],required=True);p.add_argument('--out',type=P);p.add_argument('--limits-receipt',type=P);a=p.parse_args()
    c=load(a.contract,a.pin)
    if a.action=='infer':
        vals=actual_limits()
        need(a.limits_receipt is not None and a.out is not None,'output arguments')
        with a.limits_receipt.open('x') as f:json.dump(vals,f,sort_keys=True)
    else:need(os.environ.get('CUDA_VISIBLE_DEVICES')=='','preflight CPU only')
    report=verify(c,a.backend)
    if a.action=='preflight':print(canonical(report));return
    from local_lyrics_candidates import infer
    args=argparse.Namespace(root=P(c['root']),scope=P(c['scope']),scope_pin=c['scope_sha256'],inputs=P(c['inputs']),input_pin=c['input_sha256'],backend=a.backend,out=a.out,producer=P(c['producer']),model_root=P(c['environments'][a.backend]['model_root']))
    print(canonical(infer(args)))
if __name__=='__main__':main()
