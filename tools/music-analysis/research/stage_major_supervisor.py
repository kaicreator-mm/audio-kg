"""Prospective foreground systemd phase supervisor. Requires separately
admitted exact experiment and caller-held resource locks/actual GPU checks.
No retry, no cancellation of a live or foreign unit. Retain evidence on HOLD.
"""
import argparse,os,pathlib,re,subprocess,sys,time,uuid
from stage_major import require,sha,read_json,canonical
from stage_major_cpu import write
P=pathlib.Path
FIELDS=('InvocationID','ActiveState','SubState','MainPID','ControlPID','Result','ExecMainCode','ExecMainStatus','ControlGroup','MemoryMax','MemorySwapMax','TasksMax','RuntimeMaxUSec')
def cg_snapshot():
    rel=P('/proc/self/cgroup').read_text().strip().split('::',1)[1]
    require(rel.startswith('/') and '..' not in P(rel).parts,'cgroup v2')
    cg=P('/sys/fs/cgroup')/rel.lstrip('/')
    vals={k:(cg/k).read_text().strip() for k in ('memory.max','memory.swap.max','pids.max','memory.peak','memory.swap.peak','cgroup.procs','cgroup.events')}
    require(vals['cgroup.procs'].split()==[str(os.getpid())],'unexpected surviving process in wrapper cgroup')
    # This is a post-worker in-unit measurement, not exact final service
    # lifetime peak. The separately observed unit terminal is mandatory.
    return {'group':rel,'invocation_id':os.environ['INVOCATION_ID'],'memory_max':int(vals['memory.max']),'memory_swap_max':int(vals['memory.swap.max']),'tasks_max':int(vals['pids.max']),'memory_peak':int(vals['memory.peak']),'swap_peak':int(vals['memory.swap.peak'])}
def wrapped(evidence,cmd):
    cp=subprocess.run(cmd,check=False)
    require(cp.returncode==0,'phase child failed')
    write(evidence,cg_snapshot())
def show(unit):
    args=['systemctl','--user','show',unit]+[a for k in FIELDS for a in ('-p',k)]
    r=subprocess.run(args,check=True,capture_output=True,text=True,timeout=10)
    z=dict(line.split('=',1) for line in r.stdout.splitlines() if '=' in line)
    require(set(z)==set(FIELDS),'manager property coverage')
    return z
def micros(s):
    units={'h':3600000000,'min':60000000,'s':1000000,'ms':1000,'us':1,'µs':1}
    parts=re.findall(r'(\d+)(min|ms|us|µs|h|s)',s)
    require(bool(parts) and ''.join(n+u for n,u in parts)==s.replace(' ',''),'runtime limit format')
    return sum(int(n)*units[u] for n,u in parts)
def normalize(start,end,cg,limits,req_sha,res_sha):
    inv=start['InvocationID']
    require(len(inv)==32 and int(inv,16)>0 and end['InvocationID']==inv==cg['invocation_id'],'unit invocation binding')
    require(start['ControlGroup'] and start['ControlGroup']==cg['group'],'cgroup identity')
    require(end['ActiveState']=='active' and end['SubState']=='exited' and end['Result']=='success' and end['ExecMainCode']=='1' and end['ExecMainStatus']=='0' and end['MainPID']==end['ControlPID']=='0','unit not successful exited')
    effective={'memory_max':int(end['MemoryMax']),'memory_swap_max':int(end['MemorySwapMax']),'tasks_max':int(end['TasksMax']),'runtime_max_us':micros(end['RuntimeMaxUSec'])}
    require(effective==limits and all(cg[k]==limits[k] for k in ('memory_max','memory_swap_max','tasks_max')),'effective bounds')
    require(0<cg['memory_peak']<=limits['memory_max'] and cg['swap_peak']==0,'resource peaks')
    return {'request_sha256':req_sha,'result_sha256':res_sha,'invocation_id':inv,'exit_code':0,'result':'success','main_pid':0,'control_pid':0,'active_state':'inactive','effective_limits':effective,'memory_peak':cg['memory_peak'],'swap_peak':cg['swap_peak']}
def supervise(req,work,python,command,env):
    req_sha=sha(req);r=read_json(req);require(sha(req)==req_sha,'request drift');limits=r['limits'];unit='akg-integrated-'+uuid.uuid4().hex+'.service'
    ev=work/'cgroup-observed.json';require(not ev.exists(),'fresh observation')
    require(all(k in ('CUDA_VISIBLE_DEVICES','PYTHONDONTWRITEBYTECODE','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_CACHE_DIR','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','PYTHONPATH') for k in env),'environment keys')
    args=['systemd-run','--user','--unit='+unit,'--property=Type=exec','--property=RemainAfterExit=yes','--property=MemoryAccounting=yes','--property=TasksAccounting=yes','--property=KillMode=control-group',
          '--property=MemoryMax='+str(limits['memory_max']),'--property=MemorySwapMax=0','--property=TasksMax='+str(limits['tasks_max']),'--property=RuntimeMaxSec='+str(limits['runtime_max_us']/1000000)]
    args+=['--setenv='+k+'='+v for k,v in env.items()]
    args += [str(python),str(P(__file__).resolve()),'wrap',str(ev),*command]
    # No GPU execution is permitted merely by calling this function:
    # exact prospective admission and idle checks are external requirements.
    p=subprocess.run(args,check=True,capture_output=True,text=True,timeout=20)
    write(work/'manager-launch.json',{'unit':unit,'output':p.stdout+p.stderr})
    start=show(unit);write(work/'manager-start.json',start)
    deadline=time.monotonic()+limits['runtime_max_us']/1e6+15
    while True:
        end=show(unit)
        require(end['InvocationID']==start['InvocationID'],'invocation drift')
        if end['SubState']=='exited' or end['ActiveState']=='failed':break
        require(time.monotonic()<deadline,'terminal observation timeout; HOLD')
        time.sleep(.2)
    write(work/'manager-end.json',end)
    cg=read_json(ev);res=work/'child-result.json'
    require(sha(req)==req_sha,'request drift')
    observed=normalize(start,end,cg,limits,req_sha,sha(res))
    # Manager has confirmed our exact invocation exited with zero PIDs.
    # Check that the owned cgroup is empty or removed before retiring it.
    path=P('/sys/fs/cgroup')/cg['group'].lstrip('/')
    require(path.name==unit and (not path.exists() or 'populated 0' in (path/'cgroup.events').read_text().splitlines()),'owned cgroup still populated')
    require(show(unit)==end,'terminal drift')
    subprocess.run(['systemctl','--user','stop',unit],check=True,timeout=15)
    after=show(unit);write(work/'manager-retired.json',after)
    require(after['ActiveState']=='inactive' and after['MainPID']==after['ControlPID']=='0','retirement unconfirmed')
    return observed
if __name__=='__main__':
    # Private wrapper entry, not a dispatch entry.
    require(len(sys.argv)>=4 and sys.argv[1]=='wrap','wrapper args')
    wrapped(P(sys.argv[2]),sys.argv[3:])
