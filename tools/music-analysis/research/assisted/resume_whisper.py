"""Successor only: reuse independently accepted Omni, one Whisper child.

Never edit or rerun the original failed attempt. Original contract remains
unchanged; the new independent receipt must explicitly authorize reuse and
one missing-provider execution. No knowledge admission.
"""
import argparse,contextlib,fcntl,hashlib,json,os,pathlib,re,shutil,signal,subprocess,sys,time
P=pathlib.Path
ORIGINAL='f8669f6a567d519ae8812f1f46398fc3ebbbf976a26fb573ed7df61880a2d874'
ADMISSION='2181bbeb375688f78073df492f8ca7dbb4b4139e0812fff1ef4f8d5869c3ba53'
OMNI={'omni/candidate.private.json':'fd06425ad5fc7cc9450f50211d444f5c24d859db562f27821f051a6fc27fb8e9','omni/raw.private.json':'3be9d7d03517a55f414dd3f0c268a966d01c20f7f9864d935f93f17ffa9ee7ec','omni-terminal.private.json':'6dee4898f78545f3c55f08dcc3ee7bd06eda2764eb75d49c5a3bb4ad4cb77f31','omni-limits.private.json':'ba5eb840d2ec9f22bd09b826ad8536774ef7fc3249b119027531b752b4bf73a7','attempt.private.json':'81bd7e6d3a735f5b42cf551a54325b41ad1890eadfd9c7dec8ec46c7f6b1ebaa','omni.log':'969f90bf16622e58baf2cf71e113aa9cc5a4f9593286a46c6593d21a259e25cd'}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with P(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def write(p,x):
    with p.open('x',encoding='utf8') as f:json.dump(x,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def read(p,h):
    need(P(p).is_file() and not P(p).is_symlink() and sha(p)==h,'file pin')
    return json.loads(P(p).read_bytes())
def verify(k):
    p=P(k['original_contract']);c=read(p,ORIGINAL)
    need(k['original_contract_sha256']==ORIGINAL and k['original_admission_sha256']==ADMISSION,'original pin')
    need(sha(p.parent/'admission-7375363864.private.json')==ADMISSION,'original admission')
    orig=P(c['output'])
    need(orig.is_dir() and not (orig/'whisper').exists() and not (orig/'result.private.json').exists(),'original not missing Whisper only')
    for n,h in OMNI.items():need(sha(orig/n)==h,'immutable original output')
    need(k['omni_pins']==OMNI,'Omni pin set')
    for n,h in c['sources'].items():need(sha(P(c['code_dir'])/n)==h,'original source')
    for n,h in c['dependencies'].items():need(sha(n)==h,'original dependency')
    t=json.loads((orig/'omni-terminal.private.json').read_bytes())
    need(t['systemd_run_exit']==0 and t['state']['MainPID']=='0' and t['state']['ControlPID']=='0' and t['state']['ActiveState']=='inactive','Omni terminal')
    sys.path.insert(0,c['code_dir'])
    from local_lyrics_candidates import scope_inputs,project
    from resolve_scope import read_pinned
    _,rows,units=scope_inputs(P(c['root']),P(c['scope']),c['scope_sha256'])
    inputs=read_pinned(P(c['inputs'])/'inputs.private.json',c['input_sha256'])
    a=json.loads((orig/'omni/candidate.private.json').read_bytes());q=json.loads((orig/'omni/raw.private.json').read_bytes())
    need(a['provider']=='omni' and a['manifest_sha256']==c['manifest_sha256'] and q['backend']=='omni' and q['input_pin']==c['input_sha256'] and q['acceptedClaims']==0,'Omni binding')
    need([r['unit'] for r in a['units']]==[r['unit'] for r in q['rows']]==[r['unit'] for r in inputs['units']]==units,'Omni coverage')
    for x,y,z in zip(a['units'],q['rows'],inputs['units']):
        need(x['clip_sha256']==y['clip_sha256']==z['clip_sha256']==rows[x['unit']]['clip_sha256'] and y['pcm_sha256']==z['pcm_sha256'],'Omni input binding')
        v,s=project(y['raw']);need(v==x['value'] and s==y['projection_status'],'Omni projection')
    return c,orig
def main():
    os.umask(0o077)
    def interrupted(*_):raise InterruptedError('interrupted')
    signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGHUP,interrupted)
    p=argparse.ArgumentParser();p.add_argument('action',choices=['preflight','run']);p.add_argument('--contract',type=P,required=True);p.add_argument('--pin',required=True);p.add_argument('--head',required=True);p.add_argument('--tree',required=True);p.add_argument('--admission',type=P);p.add_argument('--admission-pin');a=p.parse_args()
    k=read(a.contract,a.pin);need(k['format']=='assisted-whisper-continuation/1' and k['head']==a.head and k['tree']==a.tree and sha(__file__)==k['source_sha256'],'successor binding')
    c,orig=verify(k)
    from dual_asr_dispatch import idle,call,exact_aggregate
    e=c['environments']['whisper']; child=P(c['code_dir'])/'dual_asr_child.py'
    def command(action):return [e['python'],'-I','-B',str(child),action,'--contract',k['original_contract'],'--pin',ORIGINAL,'--backend','whisper']
    if a.action=='preflight':
        env=os.environ.copy();env['CUDA_VISIBLE_DEVICES']=''
        for x in ('PYTHONPATH','PYTHONHOME'):env.pop(x,None)
        x=subprocess.run(command('preflight'),env=env,check=True,capture_output=True,text=True,timeout=240)
        print(x.stdout.strip());print(json.dumps({'status':'WHISPER_CONTINUATION_PREFLIGHT_ONLY','omni_rows':32,'contract_sha256':a.pin,'acceptedClaims':0}));return
    need(a.admission and a.admission_pin,'independent successor receipt required')
    q=read(a.admission,a.admission_pin)
    need(q['head']==a.head and q['tree']==a.tree and q['contract_sha256']==a.pin and q['decision']=='ACCEPT_OMNI_ADMIT_ONE_WHISPER_CONTINUATION' and q['independent'] is True and type(q['review_comment_id']) is int,'successor admission')
    out=P(k['output']);need(not out.exists() and out.parent.stat().st_mode&0o077==0,'fresh private output')
    with contextlib.ExitStack() as stack:
        for n in c['locks']:
            f=stack.enter_context(open(n,'r+'));fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        # No retry. Three successive observations before launch; any busy stops
        # without consuming a new execution. No duplicate immediate gate.
        for i in range(3):
            idle(P(c['root']))
            if i<2:time.sleep(1)
        out.mkdir(mode=0o700);write(out/'attempt.private.json',{'contract_sha256':a.pin,'admission_sha256':a.admission_pin,'status':'STARTED_NO_RETRY','original_attempt_preserved':True})
        (out/'omni').mkdir(mode=0o700)
        for n,h in OMNI.items():
            if n.startswith('omni/'):
                shutil.copyfile(orig/n,out/n);need(sha(out/n)==h,'Omni copy pin')
        d=out/'whisper';d.mkdir(mode=0o700);unit='akg-229-'+a.head[:8]+'-whisper-cont.service'
        env={'CUDA_VISIBLE_DEVICES':'0','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_DATASETS_OFFLINE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMBA_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
        cmd=['systemd-run','--user','--wait','--pipe','--unit='+unit,'--property=MemoryMax=12G','--property=MemorySwapMax=0','--property=TasksMax=128','--property=RuntimeMaxSec=900','--property=UMask=0077']+['--setenv='+x+'='+v for x,v in env.items()]+command('infer')+['--out',str(d),'--limits-receipt',str(out/'whisper-limits.private.json')]
        try:
            with (out/'whisper.log').open('xb') as log:proc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=960)
        except BaseException:
            subprocess.run(['systemctl','--user','stop',unit],check=True,capture_output=True,timeout=120);raise
        s=call(['systemctl','--user','show',unit,'--property=Result,ExecMainStatus,MainPID,ControlPID,ActiveState,SubState,LoadState']);v=dict(l.split('=',1) for l in s.splitlines())
        write(out/'whisper-terminal.private.json',{'systemd_run_exit':proc.returncode,'state':v})
        need(proc.returncode==0 and v.get('ActiveState')=='inactive' and v.get('MainPID','0')=='0' and v.get('ControlPID','0')=='0' and v.get('LoadState') in ('loaded','not-found'),'terminal')
        limits=json.loads((out/'whisper-limits.private.json').read_bytes())
        need(limits['cgroup']=={'memory.max':'12884901888','memory.swap.max':'0','pids.max':'128'} and limits['systemd']=={'MemoryMax':'12884901888','MemorySwapMax':'0','TasksMax':'128','RuntimeMaxUSec':'15min'},'actual limits')
        # Terminal result and resource observation are distinct; no extra GPU
        # phase follows. Record instantaneous utilization, never infer ownership.
        obs={'gpu':call(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits']),'compute_apps_present':bool(call(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits']))}
        write(out/'post-resource.private.json',obs)
        verify(k)
        result=exact_aggregate(c,out)|{'status':'DUAL_ASR_CANDIDATES_ONLY','contract_sha256':a.pin,'original_contract_sha256':ORIGINAL,'omni_reused':True,'whisper_candidate_sha256':sha(d/'candidate.private.json'),'whisper_raw_sha256':sha(d/'raw.private.json'),'whisper_terminal_sha256':sha(out/'whisper-terminal.private.json'),'post_resource':obs}
        write(out/'result.private.json',result);print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
