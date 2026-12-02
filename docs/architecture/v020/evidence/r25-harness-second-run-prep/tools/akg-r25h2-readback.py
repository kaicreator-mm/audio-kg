"""Operator readback of the harness's second run (kaicreator-mm/audio-kg,
D.7 of #227 as carried forward): independent of the harness's own claims, from
the files on the host. Read-only (sqlite opened mode=ro&immutable=1). Prints
one JSON record; exit 0 only when every check holds. Nothing here is a
review: a limited actual-result review of the run follows separately.
Differs from the readback of the first run in three checks: the harness pin
is the second harness; the thread environment the harness reports is compared
with the run's own launch records, read here, not there; the pools it reports.
  usage: python akg-r25h2-readback.py <clone> <out> <run_report> <config> <profile> <run_log>
"""
import hashlib,json,pathlib,sqlite3,sys
P=pathlib.Path
TABLES=('stage','stage_binding','stage_origin','source','source_origin','attempt','completion','completion_binding','engine_provenance')
DROP_LAST={'attempt','engine_provenance'}   # their last column is a write time
THREAD_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMEXPR_NUM_THREADS')
EXP={'harness_sha256':'7b0e65947c155b1febf8744656ae13eb7ad68074a884e469b777c81536e2fae4','producer_sha256sums':'9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa',
     'run_report_sha256':'4dd1d56f12c395e5f8acb2dc16cf6be0526c04b4c77b603654c5af9d950f3856','config_sha256':'6a9a4edd0dfe15f82d73bb46d598e79bf0d7b75e9fe975b3aa16c4d7ca5fcc6b',
     'profile_sha256':'3c38dd6811e043e8c3555de79ad8dcf3722235b977c2e2c2efbec37c12d4c15b','overlay':'393d18458d389c9b246e64d279051357015080318d40b58b23460ecbf84d8ec4',
     'run_git_head':'3747a44947384a411e63e3b4739b96540cb2c390','run_git_tree':'248cc7262c2b30fa9d379f8c2a79ce3ab0d05d0b','run_plan_prefix':'e31af544'}
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def rows(db,t):
    try:rs=db.execute('SELECT * FROM '+t+' ORDER BY 1,2').fetchall()
    except sqlite3.OperationalError as e:
        if 'no such table' in str(e):return None
        raise
    return [r[:-1] for r in rs] if t in DROP_LAST else rs
def dig(rs):return None if rs is None else hashlib.sha256(json.dumps(rs,default=str,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def open_ro(p):return sqlite3.connect('file:'+str(P(p).resolve())+'?mode=ro&immutable=1',uri=True)
def launch_records(run_root):
    """Thread variables of each phase child of the run, from the run's own launch records."""
    out={}
    for p in sorted(P(run_root).glob('phase-*/manager-launch.json')):
        env=dict(a[len('--setenv='):].split('=',1) for a in json.loads(p.read_bytes())['command'] if a.startswith('--setenv='))
        out[p.parent.name]={k:env.get(k) for k in THREAD_KEYS}
    return out
def main():
    clone,out,run_report,config,profile,run_log=(P(a) for a in sys.argv[1:7]);producer=clone/'pipelines/music-analysis'
    c={'checks':[],'detail':{}};ok=[]
    def check(name,cond,detail=None):ok.append(bool(cond));c['checks'].append({'check':name,'ok':bool(cond)});c['detail'][name]=detail if detail is not None else bool(cond)
    rep=json.loads((out/'report.json').read_bytes());run=json.loads(P(run_report).read_bytes());cfg=json.loads(P(config).read_bytes())
    lines=[l for l in P(run_log).read_text(errors='replace').strip().splitlines() if l.startswith('{')]
    summary=json.loads(lines[-1]) if lines else {}
    check('report_sha256_equals_summary_line',sha(out/'report.json')==summary.get('sha256'),{'report':sha(out/'report.json'),'summary':summary})
    check('status_identical',rep.get('status')=='ENGINE_GPU_DIFFERENTIAL_IDENTICAL',rep.get('status'))
    check('accepted_claims_zero',rep.get('acceptedClaims')==0)
    pins=rep.get('pins',{});c['detail']['pins']=pins
    check('pin_harness',pins.get('harness_sha256')==EXP['harness_sha256']==sha(clone/'tools/music-analysis/research/engine_gpu_differential.py'))
    check('pin_producer_sha256sums',pins.get('producer_sha256sums')==EXP['producer_sha256sums']==sha(producer/'SHA256SUMS'))
    check('pin_run_report',pins.get('run_report_sha256')==EXP['run_report_sha256']==sha(run_report))
    check('pin_config',pins.get('config_sha256')==EXP['config_sha256']==sha(config))
    check('pin_profile',pins.get('profile_sha256')==EXP['profile_sha256']==sha(profile)==cfg['profile_sha256'])
    check('knowledge_overlay_recorded',sha(producer/'knowledge-consumption-overlay.json')==EXP['overlay'])
    check('run_plan_and_git',run['plan'].startswith(EXP['run_plan_prefix']) and {k:run['git'].get(k) for k in ('head','tree')}=={'head':EXP['run_git_head'],'tree':EXP['run_git_tree']}=={k:cfg['git'].get(k) for k in ('head','tree')},{'plan':run['plan'],'git':run['git']})
    te=rep.get('thread_environment') or {};launch=launch_records(run['root']);first=next(iter(launch.values())) if launch else None   # read here, from the run's own records
    c['detail']['launch_records']=launch
    check('thread_environment_adopted_equals_the_run_s_launch_records',bool(launch) and all(v==first for v in launch.values()) and te.get('adopted')==first and te.get('phases')==sorted(launch),{'adopted':te.get('adopted'),'phases':te.get('phases'),'launch_phases':sorted(launch)})
    check('thread_environment_is_one_thread',te.get('adopted')=={k:'1' for k in THREAD_KEYS},te.get('adopted'))
    check('pools_follow',te.get('pools')==[['openblas',1]],te.get('pools'))
    ids=sorted(x['id'] for x in run['tracks']);tracks=rep.get('tracks',[])   # the harness walks the run's tracks in id order; a report entry names the ledger's source id, not the track
    check('tracks_processed_in_id_order',1<=len(tracks)<=len(ids) and [(out/ids[i]).is_dir() for i in range(len(tracks))]==[True]*len(tracks),{'ids':ids,'report_entries':len(tracks)})
    per={}
    for i,t in enumerate(tracks):
        sid=ids[i];w=out/sid;r={};r['report_source_id']=t.get('source_id')
        a=open_ro(w/'original.sqlite');b=open_ro(w/'served.sqlite')
        r['integrity']=[a.execute('PRAGMA integrity_check').fetchone()[0],b.execute('PRAGMA integrity_check').fetchone()[0]]
        r['wal_remnants']={p.name:p.stat().st_size for p in w.glob('*.sqlite-*')}
        comp={}
        for n in TABLES:
            ra,rb=rows(a,n),rows(b,n);comp[n]={'rows':[None if ra is None else len(ra),None if rb is None else len(rb)],'equal':dig(ra)==dig(rb)}
        r['tables']=comp;r['all_nine_equal']=all(v['equal'] for v in comp.values())
        pa,pb=rows(a,'engine_provenance'),rows(b,'engine_provenance')
        def prov(row):return {'engine':row[2],'run_plan':row[3],'run_config_sha256':row[4],'git_head':row[5],'git_tree':row[6],'run_root':row[7],'stages':json.loads(row[8]),'served':json.loads(row[9])}
        def binds(d):return d['run_plan']==run['plan'] and d['run_config_sha256']==EXP['config_sha256'] and d['git_head']==EXP['run_git_head'] and d['git_tree']==EXP['run_git_tree']
        r['provenance_rows']=[len(pa or []),len(pb or [])]
        # before cross reuse the row is in the served ledger only; after it each engine has written the other ledger, so a complete run has one row on each side
        r['provenance']=[prov(pa[0]) if pa and len(pa)==1 else None,prov(pb[0]) if pb and len(pb)==1 else None]
        r['provenance_binds_run']=[bool(d and binds(d)) for d in r['provenance']]
        r['served_provenance']=r['provenance'][1]
        st=lambda db:sorted(x[0] for x in db.execute('SELECT status FROM attempt ORDER BY 1'))
        r['attempt_statuses']=[st(a),st(b)];r['all_reused']=r['attempt_statuses'][0]==r['attempt_statuses'][1] and set(r['attempt_statuses'][0])=={'REUSED'}
        r['completions']=[a.execute('SELECT count(*) FROM completion').fetchone()[0],b.execute('SELECT count(*) FROM completion').fetchone()[0]]
        r['served_by_engine']=t.get('engines',{}).get('served',{}).get('served')
        r['provenance_stage_names_equal_ledger']=sorted(r['served_provenance'].get('stages',{}))==sorted(x[0] for x in b.execute('SELECT name FROM stage')) if r.get('served_provenance') else False   # the provenance row names the ledger's stages with their identities; the engine's served list names the roles it served
        a.close();b.close();per[sid]=r
        check(sid+':integrity',r['integrity']==['ok','ok'],r['integrity'])
        check(sid+':nine_tables_equal',r['all_nine_equal'],{n:v['equal'] for n,v in comp.items()})
        want=[1,1] if rep.get('status')=='ENGINE_GPU_DIFFERENTIAL_IDENTICAL' else [0,1]
        check(sid+':provenance',r['provenance_rows']==want and all(r['provenance_binds_run'][i] for i in range(2) if want[i]),{'rows':r['provenance_rows'],'binds':r['provenance_binds_run']})
        check(sid+':all_reused',r['all_reused'],r['attempt_statuses'])
        check(sid+':provenance_stage_names_equal_ledger',r['provenance_stage_names_equal_ledger'],{'served_roles':r['served_by_engine'],'provenance_stages':sorted((r.get('served_provenance') or {}).get('stages',{}))})
    c['tracks']=per;c['ok']=all(ok);c['wall_ns_not_a_result']={t['source_id']:t['engines'] for t in tracks}
    print(json.dumps(c,sort_keys=True,indent=1,default=str));return 0 if c['ok'] else 1
if __name__=='__main__':raise SystemExit(main())
