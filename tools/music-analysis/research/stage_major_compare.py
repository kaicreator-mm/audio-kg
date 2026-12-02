"""Read back candidate artifact ledger and compare independent baseline exports.
No execution or production admission. The baseline must be independently
bound to the exact same plan, sources, original required observation set,
model/runtime parameters and supervised execution receipts.
"""
import contextlib,sqlite3,pathlib
from stage_major import PHASES,ADMITTED_FORMAT,require,read_json,canonical,digest,sha,verify_roles,check_plan,plan_duration
P=pathlib.Path
OBS={'acoustic','harmony_structure','production','separation','arrangement','vocal_pitch','asr_omni','association_omni','asr_whisper','association_whisper'}
def readback(root,plan):
    import json
    root=P(root).resolve();check_plan(plan);pid=digest(plan);d=plan_duration(plan);ms,mb=d['max_seconds'],d['max_bytes']
    pcm=plan['format']!=ADMITTED_FORMAT   # the source of an admitted plan is original bytes, not PCM
    roles={}
    with contextlib.closing(sqlite3.connect((root/'orchestration.sqlite').as_uri()+'?mode=ro',uri=True)) as db:   # closed, not only committed (G1 P2-1)
        require(db.execute('PRAGMA integrity_check').fetchone()[0]=='ok','ledger integrity')
        rows=db.execute('SELECT ordinal,name,receipt FROM phase ORDER BY ordinal').fetchall()
        require(len(rows)==len(PHASES),'phase coverage')
        for ordinal,((name,needs,outputs),row) in enumerate(zip(PHASES,rows)):
            require(row[:2]==(ordinal,name),'phase order')
            r=json.loads(row[2])
            require(r['phase']==name and r['plan']==pid and r['runtime']==plan['phase_runtime'][name],'receipt binding')
            ids={t['id'] for t in plan['tracks']}
            require(set(r['inputs'])==set(r['outputs'])==ids,'track coverage')
            for t in plan['tracks']:
                sid=t['id'];a=r['inputs'][sid];b=r['outputs'][sid]
                require(set(a)==set(needs) and set(b)==set(outputs),'role coverage')
                if ordinal==0:
                    require(a['source']['sha256']==t['sha256'],'source binding');roles[sid]=dict(a)
                require(a=={k:roles[sid][k] for k in needs},'dependency binding')
                verify_roles(b,root,ms,mb,pcm);roles[sid].update(b)
        expected=sorted((t['id'],pid,t['sha256'],digest(roles[t['id']])) for t in plan['tracks'])
        require(db.execute('SELECT track,plan,source_sha,measurement FROM completion ORDER BY track').fetchall()==expected,'completion binding')
    tracks=[]
    for t in plan['tracks']:
        sid=t['id'];r=roles[sid];verify_roles(r,root,ms,mb,pcm)
        v=read_json(root/r['validated_observations']['path'])
        require(v['status']=='CANDIDATE_OBSERVATIONS_ONLY' and v['acceptedClaims']==0 and set(v['observations'])==OBS,'observation coverage')
        tracks.append({'id':sid,'source_sha256':t['sha256'],'artifacts':{k:r[k]['sha256'] for k in ('separation_input','bass','drums','other','vocals','vocal16','asr_omni_raw','asr_whisper_raw')},'observations':{k:digest(v['observations'][k]) for k in sorted(OBS)}})
    return tracks
def compare(candidate,baseline,plan):
    check_plan(plan);pid=digest(plan)
    require(candidate['plan']==baseline['plan']==pid,'paired plan')
    require(candidate['arm']=='stage-major' and baseline['arm']=='original-isolated','arm identity')
    for r in (candidate,baseline):
        require(r['status']=='DONE' and r['acceptedClaims']==0 and type(r['wall_ns']) is int and r['wall_ns']>0,'successful measured arm')
        require([(t['id'],t['source_sha256']) for t in r['tracks']]==[(t['id'],t['sha256']) for t in plan['tracks']],'source coverage')
        require(all(set(t['observations'])==OBS and set(t['artifacts'])=={'separation_input','bass','drums','other','vocals','vocal16','asr_omni_raw','asr_whisper_raw'} for t in r['tracks']),'complete comparable work')
    require(candidate['tracks']==baseline['tracks'],'complete output mismatch')
    return {'status':'PAIRED_EXACT_CANDIDATE_ONLY','tracks':len(plan['tracks']),'baseline_wall_ns':baseline['wall_ns'],'candidate_wall_ns':candidate['wall_ns'],'ratio':baseline['wall_ns']/candidate['wall_ns'],'acceptedClaims':0}
