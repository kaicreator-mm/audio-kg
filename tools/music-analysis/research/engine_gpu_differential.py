"""Row-level differential of the opt-in stage-major engine against the
original engine in GPU mode, over one completed measured stage-major run.

The producer's batch CLI is corpus-driven (rclone from a pinned remote, a
pinned manifest, expected content and plan), so synthetic sources cannot go
through it. This harness drives the unchanged ``unified.track`` the way the
batch drives one source, without the corpus part: for every track of the run,
two fresh ledgers, the original engine with its real worker processes (the
only GPU use here), then the opt-in engine served from the run's verified
artifacts. Every ledger table must be row-identical, and each engine must then
find the other's stages reusable. Research evidence only: candidate artifacts,
acceptedClaims=0, nothing is admitted, no accuracy is claimed.

Guards and locks are external: run it under the same four public locks and
host checks as a stage-major arm. No retry, no fallback, no parameter change.
"""
import argparse,hashlib,json,pathlib,sqlite3,sys,time,types,os
P=pathlib.Path
HERE=P(__file__).resolve().parent
TABLES=('stage','stage_binding','stage_origin','source','source_origin','attempt','completion','completion_binding','engine_provenance')
DROP_LAST={'attempt','engine_provenance'}   # their last column is a write time: compared without it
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
    x=a.parse_args();out=P(x.out)
    require(out.parent.is_dir() and out.parent.stat().st_mode&0o077==0 and not out.exists(),'fresh private dir with private parent');out.mkdir(mode=0o700)
    producer=P(x.producer).resolve();sys.path[:0]=[str(producer)]
    import unified,language_profile as lp,acoustic
    from knowledge_consumption import runtime as kr
    from shared_pipeline import stage_major_engine as engine
    require(P(unified.__file__).resolve()==producer/'unified.py' and P(acoustic.__file__).resolve()==producer/'acoustic.py','producer import path')
    pins={'producer_sha256sums':sha(producer/'SHA256SUMS'),'profile_sha256':sha(x.profile),'run_report_sha256':x.report_sha256,'config_sha256':x.config_sha256,'harness_sha256':sha(__file__),'engine_sha256':sha(engine.__file__)}
    require(pins['profile_sha256']==x.profile_sha256,'profile pin')
    run=engine.Run(x.run_report,x.report_sha256,x.config,x.config_sha256)
    profile=lp.load(x.profile)
    xx=types.SimpleNamespace(mode='gpu',root=out,date=None,profile=profile,knowledge=None,asr=list(profile['asr_backends']),gpu_root=P(x.gpu_root),omni_root=P(x.omni_root))
    if kr.APPROVED_REFERENCE_DIGESTS:raise RuntimeError('REFERENCE_REPLAY_CONTRACT_REQUIRED')
    xx.knowledge=kr.load() if profile['knowledge'] else None   # as unified.main does
    cfg=unified.plan_config(xx);pid=unified.identity('plan',cfg)
    report={'format':'stage-major-engine-gpu-differential/1','status':'RUNNING','acceptedClaims':0,'gpu_use':'original engine worker processes only','pins':pins,'run':{'plan':run.plan,'git':run.git,'root':str(run.root)},
            'plan_identity':pid,'knowledge_enabled':bool(xx.knowledge),'asr':xx.asr,'tracks':[],'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'error':None,
            'scope':'candidate artifacts of the run\'s tracks, synthetic fixtures or privately admitted real songs (then this report stays on the authorized host); row identity of two ledgers is all that is claimed; no accuracy or knowledge admission'}
    write=lambda:(out/'report.json').write_bytes((json.dumps(report,sort_keys=True,indent=1,default=str)+'\n').encode())
    code=0
    try:
        # Sources by manifest name: synthetic fixtures are <id>.wav, an admitted original keeps its container suffix.
        names={r['id']:r['file'] for r in json.loads((P(x.fixtures)/'manifest.json').read_bytes())['files']}
        for t in run.report['tracks']:
            src=P(x.fixtures)/names[t['id']];require(src.is_file() and sha(src)==t['source_sha256'],'source bytes differ from the run: '+t['id'])
            r=differential(unified,engine,run,xx,cfg,src,out/t['id']);report['tracks'].append(r);write()
            if 'difference' in r:report['status']='ENGINE_GPU_DIFFERENTIAL_MISMATCH';code=3;break
        if code==0:report['status']='ENGINE_GPU_DIFFERENTIAL_IDENTICAL'
    except Exception as e:
        report['status']='ENGINE_GPU_DIFFERENTIAL_FAILED';report['error']=type(e).__name__+': '+str(e)[:500];code=2
        import traceback;traceback.print_exc()
    report['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime());write()
    print(json.dumps({'status':report['status'],'tracks':len(report['tracks']),'report':str(out/'report.json'),'sha256':sha(out/'report.json'),'error':report['error']},sort_keys=True))
    return code
if __name__=='__main__':raise SystemExit(main())
