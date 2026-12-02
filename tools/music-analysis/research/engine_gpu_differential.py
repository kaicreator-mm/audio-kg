"""Row-level differential of the opt-in stage-major engine against the
original engine in GPU mode, over one completed measured stage-major run.

The producer's batch CLI is corpus-driven (rclone from a pinned remote, a
pinned manifest, expected content and plan), so synthetic sources cannot go
through it. This harness drives the unchanged ``unified.track`` the way the
batch drives one source, without the corpus part: for every track of the run,
two fresh ledgers, the original engine with its real worker processes (the
only GPU use here), computed under the thread variables the run's children
were launched with, then the opt-in engine served from the run's verified
artifacts. Every ledger table must be row-identical, and each engine must then
find the other's stages reusable. Research evidence only: candidate artifacts,
acceptedClaims=0, nothing is admitted, no accuracy is claimed.

The numeric environment is part of what is compared. The run's CPU features
were computed by children launched with one thread per pool, and the same
code on the same host with the default count gives another
``harmony_structure.vector`` (two elements at 1e-7; the first run, 2026-12-02,
mismatched on exactly that). The harness therefore reads the thread variables
from the run's own launch records, adopts them, loads numpy under them before
the Producer is imported, and verifies the pools it then has; it refuses to
run otherwise. ``--check-only`` stops there: everything but the engines.

Guards and locks are external: run it under the same four public locks and
host checks as a stage-major arm. No retry, no fallback, no parameter change.
"""
import argparse,hashlib,json,pathlib,sqlite3,sys,time,types,os
P=pathlib.Path
HERE=P(__file__).resolve().parent
TABLES=('stage','stage_binding','stage_origin','source','source_origin','attempt','completion','completion_binding','engine_provenance')
DROP_LAST={'attempt','engine_provenance'}   # their last column is a write time: compared without it
THREAD_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMEXPR_NUM_THREADS')
POOL_ENV={'openblas':'OPENBLAS_NUM_THREADS','mkl':'MKL_NUM_THREADS','blis':'BLIS_NUM_THREADS','libc':'LIBCBLAS_NUM_THREADS','openmp':'OMP_NUM_THREADS'}
SETENV='--setenv='
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def rows(db,table):
    """Every row of one table ordered by its first two columns; None when the
    table does not exist. A table named in DROP_LAST loses its time column."""
    try:rs=db.execute('SELECT * FROM '+table+' ORDER BY 1,2').fetchall()
    except sqlite3.OperationalError as e:
        if 'no such table' in str(e):return None
        raise
    return [r[:-1] for r in rs] if table in DROP_LAST else rs
def compare_ledgers(a,b):
    """Table by table equality of two ledgers; each side's canonical digest is kept."""
    out={}
    for t in TABLES:
        ra,rb=rows(a,t),rows(b,t)
        ca=canonical_rows(ra);cb=canonical_rows(rb)
        out[t]={'rows_a':None if ra is None else len(ra),'rows_b':None if rb is None else len(rb),'digest_a':ca,'digest_b':cb,'equal':ca==cb}
    return out
def canonical_rows(rs):
    return None if rs is None else hashlib.sha256(json.dumps(rs,default=str,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def statuses(db):
    """Stage attempt statuses of one ledger; [] when the table does not exist."""
    try:return sorted(r[0] for r in db.execute('SELECT status FROM attempt ORDER BY 1').fetchall())
    except sqlite3.OperationalError as e:
        if 'no such table' in str(e):return []
        raise
def child_environment(run_root):
    """The thread variables the run's phase children were launched with, read
    from the run's own launch records (``phase-*/manager-launch.json``, one
    per phase); returns them with the phases they came from. None when the run
    root keeps no launch record. The phases must agree."""
    seen={}
    for p in sorted(P(run_root).glob('phase-*/manager-launch.json')):
        env=dict(a[len(SETENV):].split('=',1) for a in json.loads(p.read_bytes())['command'] if a.startswith(SETENV))
        seen[p.parent.name]={k:env.get(k) for k in THREAD_KEYS}
    if not seen:return None
    first=next(iter(seen.values()))
    require(all(v==first for v in seen.values()),"the run's phases were launched with different thread variables: "+json.dumps(seen,sort_keys=True))
    return first,sorted(seen)
def adopt_threads(threads):
    """Set the thread variables of this process, which its worker processes
    inherit. Must run before numpy or numba is first imported: the pools are
    sized when their libraries load."""
    require(set(threads)==set(THREAD_KEYS) and all(v is not None and v.isdigit() and int(v)>0 for v in threads.values()),"thread variables of the run's children: "+json.dumps(threads,sort_keys=True))
    os.environ.update(threads)
def load_pools():
    """Import numpy now, under the adopted variables. Its BLAS is sized when
    its library loads, and the Producer imports numpy lazily (inside
    ``unified.track``); threadpoolctl sees a pool only once its library is
    loaded, so without this the first pool check would see none (rehearsal on
    the host, 2026-12-02)."""
    import importlib
    importlib.import_module('numpy')
def pools():
    """[(internal api, threads)] of every BLAS/OpenMP pool loaded in this
    process; None when threadpoolctl is not installed."""
    try:import threadpoolctl
    except ImportError:return None
    return sorted((str(p.get('internal_api')),p.get('num_threads')) for p in threadpoolctl.threadpool_info())
def pools_follow(threads,loaded):
    """Do the loaded pools run with the counts the run's children had? A pool
    follows its own variable where the launch record has one, else OMP's."""
    omp=threads['OMP_NUM_THREADS']
    return bool(loaded) and all(n==int(threads.get(POOL_ENV.get(api)) or omp) for api,n in loaded)
def differential(unified,engine,run,x,cfg,src,work,source_id='source'):
    """One source through both engines and through each other's ledger.
    Returns what was measured; raises on any difference."""
    # unified.track in GPU mode creates its stem directory unconditionally, so
    # every call gets a fresh work directory, as the batch gives each attempt.
    fresh=lambda n:((P(work)/n).mkdir(mode=0o700) or P(work)/n)
    out={'source_id':source_id,'engines':{}}
    db_a=unified.open_db(P(work)/'original.sqlite');db_b=unified.open_db(P(work)/'served.sqlite')
    try:
        t=time.perf_counter_ns();h_a=unified.track(db_a,source_id,src,fresh('work-original-1'),x,cfg);w_a=time.perf_counter_ns()-t   # real worker processes: the only GPU use
        t=time.perf_counter_ns()
        with engine.serving(run) as s:h_b=unified.track(db_b,source_id,src,fresh('work-served-1'),x,cfg)   # no GPU
        w_b=time.perf_counter_ns()-t;served=sorted(s.served.get(h_b,()))
        out['engines']={'original':{'wall_ns':w_a,'attempt_statuses':statuses(db_a)},'served':{'wall_ns':w_b,'attempt_statuses':statuses(db_b),'served':served}}
        require(h_a==h_b,'content identity differs between the engines')
        tables=compare_ledgers(db_a,db_b);out['tables']=tables
        # Provenance is by design in the served ledger only at this point; it is checked here and compared after cross reuse.
        bad=[k for k,v in tables.items() if not v['equal'] and k!='engine_provenance']
        if bad:out['difference']={'tables':bad};return out
        prov=rows(db_b,'engine_provenance');require(prov and len(prov)==1 and not rows(db_a,'engine_provenance'),'provenance only in the served ledger, exactly one row')
        out['provenance']={'engine':prov[0][2],'run_plan':prov[0][3],'run_config_sha256':prov[0][4],'git_head':prov[0][5],'stages':json.loads(prov[0][8])}
        # Each engine on the other's ledger and on its own again: reuse only.
        unified.track(db_a,source_id,src,fresh('work-original-2'),x,cfg)
        with engine.serving(run):unified.track(db_b,source_id,src,fresh('work-served-2'),x,cfg)
        unified.track(db_b,source_id,src,fresh('work-original-on-served'),x,cfg)   # original on the served ledger
        with engine.serving(run):unified.track(db_a,source_id,src,fresh('work-served-on-original'),x,cfg)   # served on the original ledger
        after=compare_ledgers(db_a,db_b);out['after_cross_reuse']={'tables':after,'attempt_statuses_a':statuses(db_a),'attempt_statuses_b':statuses(db_b)}
        require(all(v['equal'] for v in after.values()),'tables differ after cross reuse')
        require(statuses(db_a)==statuses(db_b) and set(statuses(db_a))<={'REUSED'},'stages were not all reusable in both directions')
        return out
    finally:
        db_a.close();db_b.close()
def main():
    os.umask(0o077);a=argparse.ArgumentParser()
    a.add_argument('--run-report',type=P,required=True);a.add_argument('--report-sha256',required=True);a.add_argument('--config',type=P,required=True);a.add_argument('--config-sha256',required=True)
    a.add_argument('--fixtures',type=P,required=True);a.add_argument('--out',type=P,required=True);a.add_argument('--producer',type=P,required=True)
    a.add_argument('--gpu-root',type=P,required=True);a.add_argument('--omni-root',type=P,required=True);a.add_argument('--profile',type=P,required=True);a.add_argument('--profile-sha256',required=True)
    a.add_argument('--check-only',action='store_true',help='stop before the first track (identity, thread binding, pool check, the run read back, the plan); creates no output directory and uses no GPU')
    x=a.parse_args();out=P(x.out)
    if not x.check_only:require(out.parent.is_dir() and out.parent.stat().st_mode&0o077==0 and not out.exists(),'fresh private dir with private parent');out.mkdir(mode=0o700)
    # Before the Producer import: the original engine computes the run's CPU features in this process, and they
    # depend on the thread count (module docstring). Run reads the same report bytes again.
    raw=x.run_report.read_bytes();require(hashlib.sha256(raw).hexdigest()==x.report_sha256,'run report pin')
    root=P(json.loads(raw)['root'])
    bound=child_environment(root);require(bound is not None,"the run keeps no child launch record: the original engine cannot be bound to the run's thread environment")
    threads,phases=bound;adopt_threads(threads);load_pools()
    producer=P(x.producer).resolve();sys.path[:0]=[str(producer)]
    import unified,language_profile as lp,acoustic
    from knowledge_consumption import runtime as kr
    from shared_pipeline import stage_major_engine as engine
    require(P(unified.__file__).resolve()==producer/'unified.py' and P(acoustic.__file__).resolve()==producer/'acoustic.py','producer import path')
    loaded=pools();require(loaded is not None,'threadpoolctl is required to verify the thread pools of this process')
    require(pools_follow(threads,loaded),"thread pools of this process do not follow the run's children: "+str(loaded))
    pins={'producer_sha256sums':sha(producer/'SHA256SUMS'),'profile_sha256':sha(x.profile),'run_report_sha256':x.report_sha256,'config_sha256':x.config_sha256,'harness_sha256':sha(__file__),'engine_sha256':sha(engine.__file__)}
    require(pins['profile_sha256']==x.profile_sha256,'profile pin')
    run=engine.Run(x.run_report,x.report_sha256,x.config,x.config_sha256);require(run.root==root.resolve(),'run root')
    profile=lp.load(x.profile)
    xx=types.SimpleNamespace(mode='gpu',root=out,date=None,profile=profile,knowledge=None,asr=list(profile['asr_backends']),gpu_root=P(x.gpu_root),omni_root=P(x.omni_root))
    if kr.APPROVED_REFERENCE_DIGESTS:raise RuntimeError('REFERENCE_REPLAY_CONTRACT_REQUIRED')
    xx.knowledge=kr.load() if profile['knowledge'] else None   # as unified.main does
    cfg=unified.plan_config(xx);pid=unified.identity('plan',cfg)
    if x.check_only:
        print(json.dumps({'status':'ENGINE_GPU_DIFFERENTIAL_CHECK_ONLY','acceptedClaims':0,'pins':pins,'run':{'plan':run.plan,'git':run.git,'root':str(run.root)},
                          'thread_environment':{'adopted':threads,'phases':phases,'pools':loaded},'plan_identity':pid,'knowledge_enabled':bool(xx.knowledge),'asr':xx.asr},sort_keys=True,default=str));return 0
    report={'format':'stage-major-engine-gpu-differential/1','status':'RUNNING','acceptedClaims':0,'gpu_use':'original engine worker processes only','pins':pins,'run':{'plan':run.plan,'git':run.git,'root':str(run.root)},
            'thread_environment':{'adopted':threads,'phases':phases,'pools':loaded},
            'plan_identity':pid,'knowledge_enabled':bool(xx.knowledge),'asr':xx.asr,'tracks':[],'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'error':None,
            'scope':'candidate artifacts of the run\'s tracks, synthetic fixtures or privately admitted real songs (then this report stays on the authorized host); row identity of two ledgers is all that is claimed; no accuracy or knowledge admission'}
    write=lambda:(out/'report.json').write_bytes((json.dumps(report,sort_keys=True,indent=1,default=str)+'\n').encode())
    code=0
    try:
        # Sources by manifest name: synthetic fixtures are <id>.wav, an admitted original keeps its container suffix.
        names={r['id']:r['file'] for r in json.loads((P(x.fixtures)/'manifest.json').read_bytes())['files']}
        for h,t in sorted(run.tracks.items(),key=lambda kv:kv[1]['id']):   # the engine's read-back table (source sha256 -> id, observations, artifacts), in track-id order
            sid=t['id'];src=P(x.fixtures)/names[sid];require(src.is_file() and sha(src)==h,'source bytes differ from the run: '+sid)
            work=out/sid;work.mkdir(mode=0o700)   # fresh with the report directory; unified.open_db does not create parents
            r=differential(unified,engine,run,xx,cfg,src,work);report['tracks'].append(r);write()
            if 'difference' in r:report['status']='ENGINE_GPU_DIFFERENTIAL_MISMATCH';code=3;break
        if code==0:report['status']='ENGINE_GPU_DIFFERENTIAL_IDENTICAL'
    except Exception as e:
        report['status']='ENGINE_GPU_DIFFERENTIAL_FAILED';report['error']=type(e).__name__+': '+str(e)[:500];code=2
        import traceback;traceback.print_exc()
    report['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime());write()
    print(json.dumps({'status':report['status'],'tracks':len(report['tracks']),'report':str(out/'report.json'),'sha256':sha(out/'report.json'),'error':report['error']},sort_keys=True))
    return code
if __name__=='__main__':raise SystemExit(main())
