"""Top-level execution entry of the bounded stage-major research batch.

One invocation runs one arm of the exact sealed plan. The parent binds itself
to the sealed config, takes the simple public flock set, checks actual
resources, then connects request -> foreground systemd supervision ->
accepted boundary for every phase and feeds stage_major.run. No retry,
resume, model scheduling or knowledge admission. Running this program is not
an execution admission: the exact plan and an independent decision are.

Two plan kinds. Synthetic plans run the sealed pair of regenerated fixtures.
An admitted plan runs the exact original bytes of privately admitted real
songs; it needs the private admission receipt, which the plan pins and which
must have been issued for exactly this code, this config and these contents.
Everything an admitted plan produces names private contents and stays on the
authorized host.
"""
import argparse,os,pathlib,subprocess,sys,time
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parent))
import stage_major,stage_major_boundary,stage_major_supervisor
from stage_major import PHASES,ADMITTED_FORMAT,artifact,canonical,check_duration,check_plan,digest,read_json,require,sha,verify_roles,plan_duration
from stage_major_cpu import write,final_check
from stage_major_host import Busy,Locks,conflicts,settled,tree_bytes,IDLE_NEEDED
ARMS=('stage-major','original-isolated');GPU_PHASES=('demucs','omni','whisper');CPU_PHASES=('cpu','prepare','stem_cpu','finalize')
def pinned(path,h):
    require(sha(path)==h,'file pin: '+P(path).name);return read_json(path)
def git(worktree,*args):
    return subprocess.run(['git','-C',str(worktree),*args],check=True,capture_output=True,text=True,timeout=60).stdout.strip()
def bind(cfg,config_sha):
    """Parent proves it is the sealed code and runtime before touching the host."""
    import shutil
    script_dir=P(__file__).resolve().parent;worktree=script_dir.parents[2]
    require(cfg['format']=='stage-major-runtime/1' and cfg['arms']==list(ARMS),'config format')
    require(git(worktree,'rev-parse','HEAD')==cfg['git']['head'] and git(worktree,'rev-parse','HEAD^{tree}')==cfg['git']['tree'] and git(worktree,'status','--porcelain','--untracked-files=no')=='','Git identity')
    require(P(sys.executable).absolute()==P(cfg['cpu']['python']).absolute() and sha(sys.executable)==cfg['cpu']['python_sha256'],'parent interpreter')
    for n,h in cfg['scripts'].items():require(sha(script_dir/n)==h,'script drift: '+n)
    for n,h in cfg['producer_files'].items():require(sha(P(cfg['producer'])/n)==h,'producer drift: '+n)
    require(P(shutil.which('ffmpeg') or '').resolve()==P(cfg['ffmpeg']).resolve() and P(shutil.which('ffprobe') or '').resolve()==P(cfg['ffprobe']).resolve(),'decoder PATH')
    require(sha(cfg['ffmpeg'])==cfg['cpu_pins']['ffmpeg_sha256'] and sha(cfg['ffprobe'])==cfg['cpu_pins']['ffprobe_sha256'] and sha(P(cfg['producer'])/'SHA256SUMS')==cfg['cpu_pins']['producer_sha256sums'],'decoder/producer pins')
    return script_dir
def admitted_receipt(x,plan,config_sha,head,tree):
    """The private admission receipt of an admitted plan, bound twice: by the
    operator's --admission-sha and by the plan's own pin of the same bytes, and
    issued for exactly this code and this config."""
    import stage_major_admitted
    require(getattr(x,'admission',None) and getattr(x,'admission_sha',None),'an admitted plan needs --admission and --admission-sha')
    admission=pinned(x.admission,x.admission_sha);require(x.admission_sha==plan['admission']['receipt_sha256'],'--admission-sha differs from the plan pin')
    require(admission.get('issue')==plan['admission']['issue'] and admission.get('comment_id')==plan['admission']['comment_id'],'admission identity')
    stage_major_admitted.check_receipt(admission,config_sha,head,tree)
    return admission
def sealed(x):
    cfg=pinned(x.config,x.config_sha);plan=pinned(x.plan,x.plan_sha);check_plan(plan)
    require(plan['profile_sha256']==cfg['profile_sha256'] and plan['phase_runtime']=={n:digest({'config':x.config_sha,'phase':n}) for n,_,_ in PHASES},'plan/config binding')
    require(plan['source_manifest_sha256']==sha(x.fixtures/'manifest.json'),'source manifest binding')
    script_dir=bind(cfg,x.config_sha)
    import stage_major_fixtures
    admission=None
    if plan['format']==ADMITTED_FORMAT:
        # Admitted real contents: the private admission receipt the plan pins,
        # which must have been issued for exactly this code and this config.
        import stage_major_admitted   # for the loader below; admitted_receipt() binds the same name only inside itself
        admission=admitted_receipt(x,plan,x.config_sha,cfg['git']['head'],cfg['git']['tree'])
        sources,msha=stage_major_admitted.load(x.fixtures,admission)
    else:sources,msha=stage_major_fixtures.load(x.fixtures)
    require(msha==plan['source_manifest_sha256'] and all(sources[t['id']].stat().st_size<=plan_duration(plan)['max_bytes'] for t in plan['tracks']),'fixtures')
    sys.path[:0]=[cfg['producer'],cfg['candidate']]
    import features,unified,language_profile as lp
    from knowledge_consumption import runtime as kr
    here=P(cfg['producer']).resolve()
    require(P(features.__file__).resolve()==here/'features.py' and P(unified.__file__).resolve()==here/'unified.py' and P(lp.__file__).resolve()==here/'language_profile.py' and P(kr.__file__).resolve()==here/'knowledge_consumption/runtime.py','producer import path')
    if admission:
        # The producer's own probe of the source is the only duration source for admitted bytes.
        require(P(unified.acoustic.__file__).resolve()==here/'acoustic.py','producer acoustic import path')
    x.probe=(lambda path:unified.acoustic.probe(path)['duration_s']) if admission else None;x.source_pcm=admission is None
    profile=lp.load(cfg['profile']);require(profile['language']=='my' and set(profile['asr_backends'])=={'omni','whisper'},'profile scope')
    return cfg,plan,sources,script_dir,profile,features,unified,kr
def environments(cfg,scratch):
    base={'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMBA_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','NUMBA_CACHE_DIR':str(scratch/'numba-cache')}
    scratch.mkdir(mode=0o700,exist_ok=True);(scratch/'numba-cache').mkdir(mode=0o700,exist_ok=True)
    return {'cpu':base|{'CUDA_VISIBLE_DEVICES':''},'gpu':base|{'CUDA_VISIBLE_DEVICES':'0'}}
def phase_adapter(ctx,name):
    """One real supervised phase child behind the R20 adapter contract."""
    cfg=ctx['cfg'];script_dir=ctx['script_dir'];gpu=name in GPU_PHASES;limits=cfg['limits'][name]
    python=P(cfg['gpu']['omni' if name=='omni' else 'demucs_whisper']['python'] if gpu else cfg['cpu']['python'])
    def adapter(root,work,inputs):
        t=time.perf_counter_ns()
        req=stage_major_boundary.request(root,work,name,inputs,ctx['plan_sha'],ctx['plan']['phase_runtime'][name],limits,ctx['code_sha'],ctx['arm'],ctx['config_sha'],ctx['plan'].get('duration'),ctx.get('source_pcm',True))
        command=[python,'-B',script_dir/'stage_major_child.py','--request',req,'--request-sha',sha(req),'--config',ctx['config_path'],'--config-sha',ctx['config_sha'],'--root',root,'--work',work,'--arm',ctx['arm']]
        observed=stage_major_supervisor.supervise(req,work,P(cfg['cpu']['python']),command,ctx['env']['gpu' if gpu else 'cpu'],gpu=gpu,tree=ctx['tree'])
        result=stage_major_boundary.accept(root,work,req,observed)
        ctx['phases'].append(stage_major_supervisor.telemetry(work)|{'phase':name,'adapter_wall_ns':time.perf_counter_ns()-t,'child_timing':read_json(work/'child-timing.json')})
        return result
    return adapter
class Guard:
    """Actual host check at every phase boundary; busy or unknown stops the batch.
    GPU memory in use or a compute process is busy at once; a utilization
    reading above zero with neither of those is re-sampled a bounded number of
    times (NVML lag), and every reading is kept in the evidence. Before a
    model phase three idle readings in a row are required, as the producer
    requires before it loads a model (G1/G1b P2-3); elsewhere one."""
    def __init__(self,log,roots):self.log=log;self.roots=roots
    def __call__(self,name,when):
        need=IDLE_NEEDED if when=='before' and name in GPU_PHASES else 1
        s,seen=settled(self.roots,need=need);f=conflicts(s)
        quiet=lambda x:not x['compute_apps'] and x['memory_used_mib']==[0] and x['utilization_pct']==[0]
        # The bound may end on an idle reading that is not the third in a row.
        if 'GPU_NOT_IDLE' not in f and (len(seen)<need or not all(quiet(x) for x in seen[-need:])):f.append('GPU_NOT_SETTLED')
        self.log.write(canonical({'phase':name,'when':when,'conflicts':f,'gpu_samples':seen,'snapshot':s})+'\n');self.log.flush()
        require(not f,'HOST_BUSY '+name+'/'+when+': '+','.join(f))
def fresh_private(*paths):
    for p in paths:
        p=P(p).resolve();require(p.parent.is_dir() and p.parent.stat().st_mode&0o077==0 and not p.exists(),'fresh private dir with private parent: '+p.name)
def context(x,cfg,plan,sources,script_dir,tree,scratch):
    return {'cfg':cfg,'plan':plan,'plan_sha':x.plan_sha,'config_sha':x.config_sha,'config_path':P(x.config).resolve(),'code_sha':cfg['scripts']['stage_major_child.py'],'arm':x.arm,'script_dir':script_dir,'tree':tree,'env':environments(cfg,scratch),'phases':[],
            'source_pcm':getattr(x,'source_pcm',True),'probe':getattr(x,'probe',None)}   # set by sealed(): admitted original bytes are not PCM
def arm_report(x,ctx,result,wall,t0):
    report={'format':'stage-major-arm-report/1','arm':x.arm,'measured':not x.warmup,'status':'DONE' if result['status']=='CANDIDATE_ARTIFACTS_COMPLETE' else result['status'],'error':result.get('error'),
            'plan_sha256':x.plan_sha,'plan':digest(ctx['plan']),'config_sha256':x.config_sha,'git':ctx['cfg']['git'],'duration':ctx['plan'].get('duration',{'profile':'standard-120','max_seconds':120,'max_bytes':64*1024**2}),'wall_ns':wall,'driver_wall_ns':time.perf_counter_ns()-t0,'phases':ctx['phases'],'acceptedClaims':0}
    if ctx['plan']['format']==ADMITTED_FORMAT:report|={'source_kind':'admitted','admission':ctx['plan'].get('admission')}   # an admitted report names private contents: it never leaves the authorized host
    return report
def run(x):
    os.umask(0o077);t0=time.perf_counter_ns()
    cfg,plan,sources,script_dir,profile,features,unified,kr=sealed(x)
    root=P(x.root).resolve();ev=P(x.evidence).resolve();scratch=P(x.scratch or ev.parent/'scratch').resolve()
    fresh_private(root,ev);ev.mkdir(mode=0o700)
    ctx=context(x,cfg,plan,sources,script_dir,root,scratch)
    locks=Locks(cfg['locks'])
    try:locks.acquire()
    except (Busy,ValueError) as e:
        report=arm_report(x,ctx,{'status':'LEASE_BUSY'},None,t0)|{'error':str(e)};write(ev/'report.json',report);print(canonical({'status':'LEASE_BUSY','report':str(ev/'report.json'),'error':str(e)[:200]}));return 75
    try:
        guard=Guard(open(ev/'guards.jsonl','a',encoding='utf-8'),[ev.parent,root.parent])
        for i in range(3):guard('lock','post-acquire-%d'%i);time.sleep(1)
        validate=lambda root,sid,roles:final_check(root,sid,roles,profile,features,unified,kr)
        t=time.perf_counter_ns();result=stage_major.run(plan,root,sources,{n:phase_adapter(ctx,n) for n,_,_ in PHASES},guard,validate,ctx.get('probe'));wall=time.perf_counter_ns()-t
        report=arm_report(x,ctx,result,wall,t0)
        if result['status']=='CANDIDATE_ARTIFACTS_COMPLETE':
            guard('batch','after')
            from stage_major_compare import readback
            report['tracks']=readback(root,plan);report['root']=str(root)
        report['root_bytes']=tree_bytes(root) if root.exists() else 0
        write(ev/'report.json',report);print(canonical({'status':report['status'],'wall_ns':wall,'report':str(ev/'report.json'),'error':report.get('error')}))
        return 0 if report['status']=='DONE' else 2
    finally:locks.release()
def adopt(root,work,name,result,roles,plan,source_pcm=True,durations=None):
    """Same checks stage_major.run applies to one adapter result. durations
    (by track) is what an admitted plan's probe measured at the snapshot."""
    needs,outputs=next((n,o) for p,n,o in PHASES if p==name)
    require(isinstance(result,dict) and set(result)=={'runtime','terminal','outputs'} and result['runtime']==plan['phase_runtime'][name],'phase receipt identity')
    require(set(result['outputs'])==set(roles),'phase output coverage');produced={};ms,mb=plan_duration(plan)['max_seconds'],plan_duration(plan)['max_bytes']
    for sid,r in roles.items():
        verify_roles(r,root,ms,mb,source_pcm);y=result['outputs'][sid];require(set(y)==set(outputs),'output role set');produced[sid]={}
        for role,path in y.items():
            p=P(path);require(p.resolve().is_relative_to(work.resolve()),'phase output containment')
            a=artifact(p,role,root,ms,mb,source_pcm);produced[sid][role]=a;p.chmod(0o400)
        check_duration(r|produced[sid],durations.get(sid) if durations else None)
    for sid in roles:roles[sid].update(produced[sid])
def stand_ins(root,roles,cfg,max_seconds=120,max_bytes=64*1024**2,probe=None):
    """Explicit fixtures standing in for GPU outputs in CPU-only validation.
    They are not model output, carry no claim and are never published."""
    import subprocess
    work=root/'stand-in';work.mkdir(mode=0o700);ff=P(cfg['ffmpeg']);require(sha(ff)==cfg['cpu_pins']['ffmpeg_sha256'],'FFmpeg identity')
    for sid,r in roles.items():
        d=work/sid;d.mkdir(mode=0o700);src=root/r['separation_input']['path'];dur=r['separation_input']['pcm']['frames']/44100
        if probe is not None:dur=min(dur,probe(root/r['source']['path']))   # admitted original bytes: no stand-in span past the probed source
        for stem,db in (('bass','-14dB'),('drums','-9dB'),('other','-6dB'),('vocals','-3dB')):
            dst=d/(stem+'.wav')
            subprocess.run([str(ff),'-nostdin','-v','error','-i',str(src),'-map','0:a:0','-af','volume='+db,'-ac','2','-ar','44100','-c:a','pcm_s16le',str(dst)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
            r[stem]=artifact(dst,stem,root,max_seconds,max_bytes);dst.chmod(0o400)
        edges=list(range(0,int(dur),20))+[int(dur) if dur==int(dur) else dur]   # whole 20 s spans from zero, the remainder last; a real song need not be a whole number of seconds
        chunks=[{'start':a,'end':b,'text':'' if i%2 else 'CPU VALIDATION STAND-IN TEXT'} for i,(a,b) in enumerate(zip(edges,edges[1:]))]
        for i,c in enumerate(chunks):
            if not c['text']:c['status']='SKIPPED_SHORT_OR_SILENT'
        omni={'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':'UNCONDITIONED','target_language':'mya_Mymr','model':'omniASR_CTC_1B_v2','time_kind':'input_chunk_only','segments':chunks}
        whisper={'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':'my','model':'whisper-large-v3','time_kind':'decoder_segment_candidate','segments':[{'start':0,'end':min(10,dur),'text':'CPU VALIDATION STAND-IN TEXT','avg_logprob':-.2,'no_speech_prob':.1,'compression_ratio':1.1}]}
        for role,payload in (('asr_omni_raw',omni),('asr_whisper_raw',whisper)):
            dst=d/(role+'.json');write(dst,payload);r[role]=artifact(dst,role,root,max_seconds,max_bytes);dst.chmod(0o400)
def cpu_validate(x):
    """Actual qualified CPU-side integration without any GPU model work.
    Real supervised children run the four CPU phases for both arms. The GPU
    outputs they depend on are explicit stand-in fixtures; no orchestration
    completion row is written and nothing here is a pipeline result."""
    os.umask(0o077);t0=time.perf_counter_ns()
    cfg,plan,sources,script_dir,profile,features,unified,kr=sealed(x)
    out=P(x.out).resolve();scratch=P(x.scratch or out.parent/'scratch').resolve();fresh_private(out);out.mkdir(mode=0o700)
    locks=Locks(cfg['locks'])
    try:locks.acquire()
    except (Busy,ValueError) as e:write(out/'report.json',{'status':'LEASE_BUSY','error':str(e)});print(canonical({'status':'LEASE_BUSY','error':str(e)[:200]}));return 75
    arms={};status='CPU_ONLY_VALIDATION_COMPLETE';error=None;ms,mb=plan_duration(plan)['max_seconds'],plan_duration(plan)['max_bytes']   # the plan's duration profile, as the coordinator uses it
    sp,probe=x.source_pcm,x.probe   # set by sealed(): admitted original bytes are not PCM and need the probe
    try:
        guard=Guard(open(out/'guards.jsonl','a',encoding='utf-8'),[out.parent])
        for i in range(3):guard('lock','post-acquire-%d'%i);time.sleep(1)
        for arm in ARMS:
            x.arm=arm;root=out/arm;ctx=context(x,cfg,plan,sources,script_dir,root,scratch);roles={};durations={}
            guard('cpu-validation','before-'+arm)
            root.mkdir(mode=0o700)
            for sid,src in sources.items():
                p=root/sid;p.mkdir(mode=0o700);dest=p/('source'+src.suffix.lower())   # an admitted original keeps its container suffix, as the producers' snapshot does
                with src.open('rb') as fi,dest.open('xb') as fo:fo.write(fi.read())
                require(sha(dest)==sha(src)==next(t['sha256'] for t in plan['tracks'] if t['id']==sid),'source snapshot');dest.chmod(0o400);roles[sid]={'source':artifact(dest,'source',root,ms,mb,sp)}
                if probe is not None:durations[sid]=probe(dest)
            for name in ('cpu','prepare'):
                work=root/('phase-'+name);work.mkdir(mode=0o700);needs=next(n for p,n,_ in PHASES if p==name)
                guard(name,'before');adopt(root,work,name,phase_adapter(ctx,name)(root,work,{sid:{k:r[k] for k in needs} for sid,r in roles.items()}),roles,plan,sp,durations);guard(name,'after')
            stand_ins(root,roles,cfg,ms,mb,probe)   # (found by the first long validation: the stand-ins still used the 120 s default)
            for name in ('stem_cpu','finalize'):
                work=root/('phase-'+name);work.mkdir(mode=0o700);needs=next(n for p,n,_ in PHASES if p==name)
                guard(name,'before');adopt(root,work,name,phase_adapter(ctx,name)(root,work,{sid:{k:r[k] for k in needs} for sid,r in roles.items()}),roles,plan,sp,durations);guard(name,'after')
            for sid,r in roles.items():verify_roles(r,root,ms,mb,sp);final_check(root,sid,r,profile,features,unified,kr)
            arms[arm]={'root':str(root),'phases':ctx['phases'],'artifacts':{sid:{k:a['sha256'] for k,a in r.items()} for sid,r in roles.items()}}
    except Exception as e:status='CPU_ONLY_VALIDATION_FAILED';error=type(e).__name__+': '+str(e)[:300]
    finally:locks.release()
    differences=[]
    if len(arms)==2:
        for sid in plan['tracks']:
            sid=sid['id']
            for role,h in arms[ARMS[0]]['artifacts'][sid].items():
                if arms[ARMS[1]]['artifacts'][sid].get(role)!=h:differences.append(sid+':'+role)
        if differences:status='CPU_ONLY_VALIDATION_FAILED'
    report={'format':'stage-major-cpu-validation/1','status':status,'error':error,'differences':differences,'gpu_artifacts':'STAND_IN_FIXTURES_NOT_MODEL_OUTPUT','orchestration_completion_written':False,
            'plan_sha256':x.plan_sha,'config_sha256':x.config_sha,'git':cfg['git'],'arms':arms,'driver_wall_ns':time.perf_counter_ns()-t0,'acceptedClaims':0}
    if plan['format']==ADMITTED_FORMAT:report|={'source_kind':'admitted','admission':plan.get('admission')}   # names private contents: it never leaves the authorized host
    write(out/'report.json',report);print(canonical({k:report[k] for k in ('status','error','differences')}));return 0 if status=='CPU_ONLY_VALIDATION_COMPLETE' else 2
def metrics(p):
    keys=('adapter_wall_ns','launch_ns','unit_wall_ns','child_wall_ns','cpu_usage_usec','cpu_user_usec','cpu_system_usec','children_user_s','children_system_s','memory_peak','swap_peak','pids_peak','alive_samples','gpu_samples','gpu_memory_peak_mib','gpu_util_max_pct','tree_bytes_peak')
    return {k:p.get(k) for k in keys}|{'child':p.get('child_timing')}
def compare(x):
    candidate=read_json(x.candidate);baseline=read_json(x.baseline);plan=read_json(x.plan)
    require(candidate.get('measured') is True and baseline.get('measured') is True and candidate['config_sha256']==baseline['config_sha256'] and candidate['plan_sha256']==baseline['plan_sha256'],'paired measured arms of one sealed contract')
    from stage_major_compare import compare as paired
    rows=[{'phase':n,'baseline':metrics(next(p for p in baseline['phases'] if p['phase']==n)),'candidate':metrics(next(p for p in candidate['phases'] if p['phase']==n))} for n,_,_ in PHASES]
    scope={'wall_ns':'Parent-side whole foreground batch: source snapshot, every phase boundary artifact recheck, supervision launch and retire, all seven children and the final semantic check. Lock acquisition, idle checks and report writing are outside it (driver_wall_ns includes them).',
           'unit_wall_ns':'Systemd main process start to exit of the supervised unit, wrapper and child tree included.','child_wall_ns':'Child process as timed by the wrapper; its sidecar splits pin verification from phase computation.',
           'model_timing':'Candidate children time model load and inference inside the resident process. The original-isolated arm runs the original worker process per track, which reports no internal split; each process wall includes its own model verification and load.',
           'cpu_time':'cgroup cpu.stat usage_usec of the whole supervised unit tree.','memory_peak':'cgroup memory.peak of the supervised unit, wrapper included, read after the child exited while the unit was still alive.',
           'gpu_memory_peak_mib':'Whole-device nvidia-smi samples taken while the child ran (about 0.5 s cadence). Torch allocator peaks are reported by candidate children only and are not device figures.',
           'tree_bytes_peak':'Sampled size of the private artifact root while each child ran.','caution':'One paired synthetic batch. Component speedups are neither added nor inferred; accuracy, real songs and knowledge admission are not measured.'}
    try:z=paired(candidate,baseline,plan)|{'phases':rows,'measurement_scope':scope}
    except ValueError as e:
        diff=[c['id']+':'+k for c,b in zip(candidate['tracks'],baseline['tracks']) if c['id']==b['id'] for k in sorted(set(c['observations'])|set(c['artifacts'])) if (c['observations'].get(k,c['artifacts'].get(k))!=b['observations'].get(k,b['artifacts'].get(k)))]
        z={'status':'OUTPUT_MISMATCH','error':str(e)[:300],'role_differences':diff,'phases':rows,'measurement_scope':scope,'acceptedClaims':0}
    if x.out:write(x.out,z)
    print(canonical({k:z[k] for k in ('status','ratio','baseline_wall_ns','candidate_wall_ns') if k in z}|{'error':z.get('error'),'role_differences':z.get('role_differences')}))
    return 0 if z['status']=='PAIRED_EXACT_CANDIDATE_ONLY' else 2
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
    r=sub.add_parser('run');r.add_argument('--arm',choices=ARMS,required=True);r.add_argument('--warmup',action='store_true');r.add_argument('--root',type=P,required=True);r.add_argument('--evidence',type=P,required=True)
    c=sub.add_parser('cpu-validate');c.add_argument('--out',type=P,required=True)
    for q in (r,c):
        q.add_argument('--config',type=P,required=True);q.add_argument('--config-sha',required=True);q.add_argument('--plan',type=P,required=True);q.add_argument('--plan-sha',required=True);q.add_argument('--fixtures',type=P,required=True);q.add_argument('--scratch',type=P)
        q.add_argument('--admission',type=P);q.add_argument('--admission-sha')   # an admitted plan: both required (the private admission receipt and its pin)
    m=sub.add_parser('compare');m.add_argument('--candidate',type=P,required=True);m.add_argument('--baseline',type=P,required=True);m.add_argument('--plan',type=P,required=True);m.add_argument('--out',type=P)
    x=p.parse_args()
    raise SystemExit({'run':run,'cpu-validate':cpu_validate,'compare':compare}[x.action](x))
if __name__=='__main__':main()
