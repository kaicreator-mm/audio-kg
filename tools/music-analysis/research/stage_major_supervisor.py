"""Foreground systemd phase supervisor. Requires separately admitted exact
experiment and caller-held resource locks/actual GPU checks.
No retry, no cancellation of a live or foreign unit. Retain evidence on HOLD.
R23: effective cgroup limits are read while the unit is alive (wrapper before
the child, supervisor during it), whole-device GPU and tree-size samples are
taken while the child runs, and terminal CPU accounting is kept.
"""
import argparse,errno,json,os,pathlib,re,subprocess,sys,time,uuid
from stage_major import require,sha,read_json
from stage_major_cpu import write
from stage_major_host import run,tree_bytes
P=pathlib.Path
FIELDS=('InvocationID','ActiveState','SubState','MainPID','ControlPID','Result','ExecMainCode','ExecMainStatus','ControlGroup','MemoryMax','MemorySwapMax','TasksMax','RuntimeMaxUSec')
EXTRA=('CPUUsageNSec','MemoryPeak','MemorySwapPeak','TasksCurrent','TasksPeak','ExecMainStartTimestampMonotonic','ExecMainExitTimestampMonotonic')
ENV_KEYS=('CUDA_VISIBLE_DEVICES','PYTHONDONTWRITEBYTECODE','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_CACHE_DIR','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','PYTHONPATH')
POLL=.2;GPU_EVERY=.5
def cg_read(group):
    """Raw cgroup v2 files of one group; optional kernel counters may be absent."""
    require(group.startswith('/') and '..' not in P(group).parts,'cgroup v2 path')
    d=P('/sys/fs/cgroup')/group.lstrip('/')
    text=lambda n:(d/n).read_text().strip()
    z={'group':group,'memory.max':text('memory.max'),'memory.swap.max':text('memory.swap.max'),'pids.max':text('pids.max'),'cgroup.procs':text('cgroup.procs').split(),'cpu.stat':dict(l.split() for l in text('cpu.stat').splitlines())}
    for n in ('memory.current','memory.peak','memory.swap.peak','pids.current','pids.peak','runtime.max','memory.events'):
        if (d/n).is_file():z[n]=text(n)
    # memory.peak counts file pages charged to the unit as well as anonymous
    # memory (e2e-r23-3: a Demucs unit peaked 4.5 GiB with the same code that
    # had peaked 1.1 GiB before other projects evicted the library pages).
    # The two are kept apart in every live sample.
    if (d/'memory.stat').is_file():z['memory.stat']={w[0]:int(w[1]) for w in (l.split() for l in text('memory.stat').splitlines()) if w[0] in ('anon','file')}
    return z
def cg_limits(z):
    """Effective bounds from the group's own files; 'max' is never a bound."""
    require(z['memory.max'].isdigit() and int(z['memory.max'])>0 and z['pids.max'].isdigit() and int(z['pids.max'])>0 and z['memory.swap.max'].isdigit(),'unbounded cgroup limit')
    return {'memory_max':int(z['memory.max']),'memory_swap_max':int(z['memory.swap.max']),'tasks_max':int(z['pids.max'])}
def cg_snapshot():
    """Wrapper-side observation inside the live unit, wrapper being alone."""
    rel=P('/proc/self/cgroup').read_text().strip().split('::',1)[1]
    require(rel.startswith('/') and '..' not in P(rel).parts,'cgroup v2')
    z=cg_read(rel)
    require(z['cgroup.procs']==[str(os.getpid())],'unexpected surviving process in wrapper cgroup')
    for n in ('memory.current','memory.peak','memory.swap.peak','pids.peak'):require(n in z and z[n].isdigit(),n)
    z.update(cg_limits(z))
    z.update({'invocation_id':os.environ['INVOCATION_ID'],'memory_peak':int(z['memory.peak']),'swap_peak':int(z['memory.swap.peak']),'pids_peak':int(z['pids.peak']),'memory_current':int(z['memory.current']),'cpu_usage_usec':int(z['cpu.stat']['usage_usec']),'cpu_user_usec':int(z['cpu.stat'].get('user_usec',0)),'cpu_system_usec':int(z['cpu.stat'].get('system_usec',0))})
    # Peaks are read after the worker exit while the wrapper still owns the
    # unit. The separately observed unit terminal remains mandatory.
    return z
def vanished(e):
    """An OSError from reading a cgroup that systemd already removed."""
    return isinstance(e,OSError) and e.errno in (errno.ENODEV,errno.ENOENT)
def populated(path):
    """cgroup.events lines of a unit cgroup, or [] once the cgroup is gone."""
    try:return (path/'cgroup.events').read_text().splitlines()
    except OSError as e:
        if not vanished(e):raise
        return []
def live(group):
    """Supervisor-side sample of the running child's unit cgroup."""
    z=cg_read(group)
    return {'memory_current':int(z['memory.current']),'memory_peak':int(z.get('memory.peak','0')),'pids_current':int(z.get('pids.current','0')),'procs':len(z['cgroup.procs']),'limits':cg_limits(z),'runtime_max':z.get('runtime.max'),'cpu_usage_usec':int(z['cpu.stat']['usage_usec']),'anon':z.get('memory.stat',{}).get('anon'),'file':z.get('memory.stat',{}).get('file')}
def gpu_sample(runner):
    """Whole-device facts; allocator figures are reported separately by the child."""
    m,u=runner(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits']).strip().split(',')
    return {'gpu_memory_used_mib':int(m),'gpu_util_pct':int(u)}
def wrapped(evidence,cmd):
    work=P(evidence).resolve().parent;t=time.perf_counter_ns()
    write(work/'cgroup-start.json',cg_snapshot())
    with open(work/'child-stdout.txt','xb') as out,open(work/'child-stderr.txt','xb') as err:cp=subprocess.run(cmd,check=False,stdout=out,stderr=err)
    z=cg_snapshot();c=os.times()
    z.update({'child_returncode':cp.returncode,'child_wall_ns':time.perf_counter_ns()-t,'children_user_s':c.children_user,'children_system_s':c.children_system})
    write(evidence,z)
    require(cp.returncode==0,'phase child failed')
def show(unit,runner):
    r=runner(['systemctl','--user','show',unit]+[a for k in FIELDS+EXTRA for a in ('-p',k)],timeout=10)
    z=dict(l.split('=',1) for l in r.splitlines() if '=' in l)
    require(set(FIELDS)<=set(z),'manager property coverage')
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
def supervise(req,work,python,command,env,gpu=False,tree=None,runner=run):
    """One child in a fresh transient unit; returns the observed terminal
    contract for stage_major_boundary.accept. The child's own claims are never
    used as evidence. No GPU execution is permitted merely by calling this
    function: exact prospective admission and idle checks are external.
    A supervisor-side error never cancels a live unit; a unit of ours that has
    already exited when such an error happens is retired here, with every
    observation kept, so that it cannot block the next batch.
    """
    try:return _supervise(req,work,python,command,env,gpu,tree,runner)
    except BaseException:
        try:
            u=read_json(work/'manager-launch.json')['unit'];z=show(u,runner)
            if z['SubState'] in ('exited','dead') or z['ActiveState'] in ('failed','inactive'):
                subprocess.run(['systemctl','--user','stop',u],check=False,timeout=15);subprocess.run(['systemctl','--user','reset-failed',u],check=False,timeout=15)
                if not (work/'manager-retired.json').exists():write(work/'manager-retired.json',show(u,runner))
        except Exception:pass
        raise
def _supervise(req,work,python,command,env,gpu,tree,runner):
    req_sha=sha(req);r=read_json(req);require(sha(req)==req_sha,'request drift');limits=r['limits'];unit='akg-integrated-'+uuid.uuid4().hex+'.service'
    ev=work/'cgroup-observed.json';require(not ev.exists(),'fresh observation')
    require(set(env)<=set(ENV_KEYS),'environment keys')
    args=['systemd-run','--user','--unit='+unit,'--property=Type=exec','--property=RemainAfterExit=yes','--property=MemoryAccounting=yes','--property=TasksAccounting=yes','--property=KillMode=control-group',
          '--property=MemoryMax='+str(limits['memory_max']),'--property=MemorySwapMax=0','--property=TasksMax='+str(limits['tasks_max']),'--property=RuntimeMaxSec='+str(limits['runtime_max_us']/1000000)]
    args+=['--setenv='+k+'='+v for k,v in sorted(env.items())]
    args+=[str(python),str(P(__file__).resolve()),'wrap',str(ev),*[str(a) for a in command]]
    t0=time.perf_counter_ns();p=subprocess.run(args,check=True,capture_output=True,text=True,timeout=20)
    write(work/'manager-launch.json',{'unit':unit,'command':args,'output':p.stdout+p.stderr,'launch_ns':time.perf_counter_ns()-t0})
    start=show(unit,runner);write(work/'manager-start.json',start)
    alive=[];rows=[];last_gpu=0.0
    with (work/'resource-samples.jsonl').open('x') as log:
        def poll(z):
            nonlocal last_gpu
            row={'t_ns':time.monotonic_ns(),'active_state':z['ActiveState'],'sub_state':z['SubState']}
            if z['SubState']=='running' and z['ControlGroup']:
                try:a=live(z['ControlGroup'])
                except OSError as e:
                    # The child ended between the manager query and this read and systemd has already removed the unit's cgroup. That is not a failure of the child: the terminal is observed on the next query. Seen once as ENODEV on the twelfth supervised child.
                    if not vanished(e):raise
                    row['cgroup_vanished']=e.errno;log.write(json.dumps(row)+'\n');log.flush();rows.append(row);return
                alive.append(a);row.update(a,alive=True)
                if gpu and time.monotonic()-last_gpu>=GPU_EVERY:row.update(gpu_sample(runner));last_gpu=time.monotonic()
                if tree is not None:row['tree_bytes']=tree_bytes(tree)
            log.write(json.dumps(row)+'\n');log.flush();rows.append(row)
        poll(start);deadline=time.monotonic()+limits['runtime_max_us']/1e6+15
        while True:
            end=show(unit,runner)
            require(end['InvocationID']==start['InvocationID'],'invocation drift')
            if end['SubState']=='exited' or end['ActiveState']=='failed':break
            poll(end)
            require(time.monotonic()<deadline,'terminal observation timeout; HOLD')
            time.sleep(POLL)
    write(work/'manager-end.json',end)
    cg=read_json(ev);res=work/'child-result.json'
    require(sha(req)==req_sha,'request drift')
    if cg['child_returncode']!=0 or not res.is_file():
        # Own unit only, already exited: retire it and keep every observation.
        subprocess.run(['systemctl','--user','stop',unit],check=False,timeout=15);subprocess.run(['systemctl','--user','reset-failed',unit],check=False,timeout=15)
        write(work/'manager-retired.json',show(unit,runner))
        raise ValueError('phase child failed with exit code '+str(cg['child_returncode']))
    observed=normalize(start,end,cg,limits,req_sha,sha(res))
    # Effective limits while alive: read from inside the unit before the child,
    # and from the supervisor side while the child was running.
    pre=read_json(work/'cgroup-start.json');keys=('memory_max','memory_swap_max','tasks_max')
    require(pre['invocation_id']==observed['invocation_id'] and all(pre[k]==limits[k] for k in keys),'live effective bounds before child')
    require(all(all(a['limits'][k]==limits[k] for k in keys) for a in alive),'live effective bounds during child')
    path=P('/sys/fs/cgroup')/cg['group'].lstrip('/')
    require(path.name==unit and (not path.exists() or 'populated 0' in populated(path)),'owned cgroup still populated')
    require(show(unit,runner)==end,'terminal drift')
    runner(['systemctl','--user','stop',unit],timeout=15)
    after=show(unit,runner);write(work/'manager-retired.json',after)
    require(after['ActiveState']=='inactive' and after['MainPID']==after['ControlPID']=='0','retirement unconfirmed')
    return observed
def telemetry(work):
    """What supervision observed around one child, independent of its claims."""
    work=P(work);load=lambda n:read_json(work/n)
    launch,start,end,pre,cg=(load(n) for n in ('manager-launch.json','manager-start.json','manager-end.json','cgroup-start.json','cgroup-observed.json'))
    rows=[json.loads(l) for l in (work/'resource-samples.jsonl').read_text().splitlines() if l.strip()]
    mono=lambda z,k:int(z[k]) if z.get(k,'').isdigit() else None
    a,b=mono(start,'ExecMainStartTimestampMonotonic'),mono(end,'ExecMainExitTimestampMonotonic')
    alive=[r for r in rows if r.get('alive')];g=[r for r in rows if 'gpu_memory_used_mib' in r];t=[r['tree_bytes'] for r in rows if 'tree_bytes' in r];split=[r for r in alive if isinstance(r.get('anon'),int)]
    peak=lambda xs,k:max(x[k] for x in xs) if xs else None
    return {'unit':launch['unit'],'invocation_id':cg['invocation_id'],'launch_ns':launch['launch_ns'],'unit_wall_ns':(b-a)*1000 if a is not None and b is not None and b>=a else None,
            'child_wall_ns':cg['child_wall_ns'],'child_returncode':cg['child_returncode'],'cpu_usage_usec':cg['cpu_usage_usec'],'cpu_user_usec':cg['cpu_user_usec'],'cpu_system_usec':cg['cpu_system_usec'],
            'children_user_s':cg['children_user_s'],'children_system_s':cg['children_system_s'],'memory_peak':cg['memory_peak'],'swap_peak':cg['swap_peak'],'pids_peak':cg['pids_peak'],
            'effective_limits':{k:cg[k] for k in ('memory_max','memory_swap_max','tasks_max')},'alive_samples':len(alive),'alive_memory_current_peak':peak(alive,'memory_current'),'alive_procs_max':peak(alive,'procs'),
            'alive_anon_peak':peak(split,'anon'),'alive_file_peak':peak(split,'file'),
            'alive_runtime_max':sorted({a['runtime_max'] for a in alive if a['runtime_max'] is not None}),'gpu_samples':len(g),'gpu_memory_peak_mib':peak(g,'gpu_memory_used_mib'),'gpu_util_max_pct':peak(g,'gpu_util_pct'),
            'tree_bytes_peak':max(t) if t else None,'manager_terminal':{k:end.get(k) for k in EXTRA}}
if __name__=='__main__':
    # Private wrapper entry, not a dispatch entry.
    require(len(sys.argv)>=4 and sys.argv[1]=='wrap','wrapper args')
    wrapped(P(sys.argv[2]),sys.argv[3:])
