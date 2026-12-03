"""Single bounded foreground supervisor; no scheduling, retry, or external transfer."""
import argparse, contextlib, fcntl, hashlib, json, os, pathlib, re, shutil, subprocess, time, signal
P=pathlib.Path
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with P(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def write(p,x):
    with p.open('x',encoding='utf8') as f:json.dump(x,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def call(args,timeout=30):
    return subprocess.run(args,check=True,capture_output=True,text=True,timeout=timeout).stdout.strip()
def idle(root):
    need(call(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits']).replace(' ','')=='0,0','GPU not idle')
    need(not call(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits']),'GPU compute processes')
    units=call(['systemctl','list-units','--state=active,activating','--no-legend','--plain'])+'\n'+call(['systemctl','--user','list-units','--state=active,activating','--no-legend','--plain'])
    need(not re.search(r'(^|\s)(akg-|mt-pruning|mt-prune)',units,re.M),'conflicting unit')
    mem=int(next(l.split()[1] for l in P('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))
    need(mem>=16*1024*1024 and shutil.disk_usage(root).free>=2*1024**3,'RAM/disk')
def exact_aggregate(c,out):
    import sys
    sys.path.insert(0,c['code_dir'])
    from local_lyrics_candidates import scope_inputs
    from assisted_reference import prepare
    b,rows,units=scope_inputs(P(c['root']),P(c['scope']),c['scope_sha256'])
    paths=[]
    for backend in ('omni','whisper'):
        p=out/backend/'candidate.private.json';q=out/backend/'raw.private.json'
        obj=json.loads(p.read_bytes());raw=json.loads(q.read_bytes())
        need(obj['provider']==backend and obj['manifest_sha256']==c['manifest_sha256'] and obj['role']=='lyrics','candidate identity')
        need([r['unit'] for r in obj['units']]==units and all(r['clip_sha256']==rows[r['unit']]['clip_sha256'] for r in obj['units']),'exact candidate coverage')
        need(raw['input_pin']==c['input_sha256'] and raw['backend']==backend and raw['acceptedClaims']==0 and [r['unit'] for r in raw['rows']]==units,'raw binding')
        paths.append(p)
    bundle=prepare(b/'blind-manifest.private.json',c['manifest_sha256'],P(c['scope']),'lyrics',paths)
    need(len(bundle['units'])==32 and all(len(r['candidates'])==2 for r in bundle['units']),'paired coverage')
    p=out/'lyrics-bundle.private.json';write(p,bundle)
    from collections import Counter
    return {'units':32,'providers':2,'agreement':dict(Counter(r['agreement'] for r in bundle['units'])),'bundle_sha256':sha(p),'acceptedClaims':0}
def main():
    os.umask(0o077)
    def interrupt(signum,frame):raise InterruptedError('dispatch interrupted')
    signal.signal(signal.SIGTERM,interrupt)
    signal.signal(signal.SIGHUP,interrupt)
    p=argparse.ArgumentParser();p.add_argument('action',choices=['preflight','run']);p.add_argument('--contract',type=P,required=True);p.add_argument('--pin',required=True);p.add_argument('--head',required=True);p.add_argument('--tree',required=True);p.add_argument('--admission',type=P);p.add_argument('--admission-pin');a=p.parse_args()
    need(sha(a.contract)==a.pin,'contract hash');c=json.loads(a.contract.read_bytes());need(c['format']=='assisted-dual-asr-dispatch/1' and c['head']==a.head and c['tree']==a.tree,'exact git identity')
    need(P(__file__).resolve()==P(c['code_dir'])/'dual_asr_dispatch.py' and sha(__file__)==c['sources']['dual_asr_dispatch.py'],'entrypoint')
    for n,h in c['sources'].items():need(sha(P(c['code_dir'])/n)==h,'source before dispatch')
    need(c['limits']=={'memory_bytes':12884901888,'swap_bytes':0,'tasks':128,'seconds':900},'limits')
    child=P(c['code_dir'])/'dual_asr_child.py'
    def command(backend,action):
        e=c['environments'][backend]
        return [e['python'],'-I','-B',str(child),action,'--contract',str(a.contract),'--pin',a.pin,'--backend',backend]
    if a.action=='preflight':
        for b in ('omni','whisper'):
            env=os.environ.copy();env['CUDA_VISIBLE_DEVICES']=''
            for k in ('PYTHONPATH','PYTHONHOME'):env.pop(k,None)
            x=subprocess.run(command(b,'preflight'),env=env,check=True,capture_output=True,text=True,timeout=240)
            print(x.stdout.strip(),flush=True)
        print(json.dumps({'status':'PREFLIGHT_ONLY_NO_GPU','contract_sha256':a.pin,'acceptedClaims':0}));return
    # Operator supplies independently accepted canonical receipt. External authenticity checked by controller, not by a local JSON field.
    need(a.admission and a.admission_pin and sha(a.admission)==a.admission_pin,'admission receipt pin')
    q=json.loads(a.admission.read_bytes());need(q['head']==a.head and q['tree']==a.tree and q['contract_sha256']==a.pin and q['decision']=='ADMIT_ONE_BOUNDED_DUAL_ASR_BATCH' and q['independent'] is True and isinstance(q['review_comment_id'],int),'admission scope')
    out=P(c['output']);need(not out.exists() and out.parent.stat().st_mode&0o077==0,'fresh private output')
    with contextlib.ExitStack() as stack:
        for name in c['locks']:
            f=stack.enter_context(open(name,'r+'));fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        idle(P(c['root']));out.mkdir(mode=0o700)
        write(out/'attempt.private.json',{'contract_sha256':a.pin,'admission_sha256':a.admission_pin,'status':'STARTED_NO_RETRY'})
        reports=[]
        for b in ('omni','whisper'):
            idle(P(c['root']));d=out/b;d.mkdir(mode=0o700);unit='akg-229-'+a.head[:8]+'-'+b+'.service'
            env={'CUDA_VISIBLE_DEVICES':'0','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_DATASETS_OFFLINE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMBA_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
            cmd=['systemd-run','--user','--wait','--pipe','--unit='+unit,'--property=MemoryMax=12G','--property=MemorySwapMax=0','--property=TasksMax=128','--property=RuntimeMaxSec=900','--property=UMask=0077']+['--setenv='+k+'='+v for k,v in env.items()]+command(b,'infer')+['--out',str(d),'--limits-receipt',str(out/(b+'-limits.private.json'))]
            try:
                with (out/(b+'.log')).open('xb') as log:
                    proc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=960)
            except BaseException:
                # Only terminate the unit created by this attempt, not other workloads.
                subprocess.run(['systemctl','--user','stop',unit],check=True,timeout=120,capture_output=True)
                raise
            status=call(['systemctl','--user','show',unit,'--property=Result,ExecMainStatus,MainPID,ControlPID,ActiveState,SubState,LoadState'])
            v=dict(l.split('=',1) for l in status.splitlines())
            write(out/(b+'-terminal.private.json'),{'systemd_run_exit':proc.returncode,'state':v})
            need(proc.returncode==0 and v.get('ActiveState')=='inactive' and v.get('MainPID','0')=='0' and v.get('ControlPID','0')=='0' and v.get('LoadState') in ('loaded','not-found'),'terminal status')
            actual=json.loads((out/(b+'-limits.private.json')).read_bytes())
            need(actual['cgroup']=={'memory.max':'12884901888','memory.swap.max':'0','pids.max':'128'} and actual['systemd']['RuntimeMaxUSec']=='15min' and actual['systemd']['MemoryMax']=='12884901888' and actual['systemd']['MemorySwapMax']=='0' and actual['systemd']['TasksMax']=='128','actual limit receipt')
            idle(P(c['root']))
            reports.append({'backend':b,'candidate_sha256':sha(d/'candidate.private.json'),'raw_sha256':sha(d/'raw.private.json'),'terminal_sha256':sha(out/(b+'-terminal.private.json'))})
        result=exact_aggregate(c,out)|{'status':'DUAL_ASR_CANDIDATES_ONLY','contract_sha256':a.pin,'backends':reports}
        write(out/'result.private.json',result);print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()
