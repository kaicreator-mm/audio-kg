"""Operator readback of the admitted real-song paired run (the readback
amendment of audio-kg #226 condition 7: everything of the long readback plus
the comparison with the historical original-path ledger of #202).

Independent of the children's and the entry's own claims as far as files
allow: every number below is recomputed from the admitted plan, the arm roots
and the raw supervision and sample files. Read-only on the run roots. Candidate
artifacts only; acceptedClaims=0. Torch allocator peaks are process-local,
never device figures. Component speedups are neither added nor multiplied.

Privacy: the JSON record this writes names content hashes and artifact hashes;
it stays on the authorized host (umask 077, private root). What is printed to
stdout holds counts, totals, walls, peaks and equality verdicts only: no
content hash, no source id beyond the opaque track id, no payload.
  argv: <research dir> <label> <code head> <code tree> <plan sha> <config sha> <contract dir name> <historical sqlite>
"""
import contextlib,json,hashlib,pathlib,sqlite3,sys
sys.path.insert(0,sys.argv[1].rstrip('/')+'/repo/tools/music-analysis/research')
from stage_major import PHASES,STEMS,WAV,read_json,sha,require,canonical,digest,plan_duration,verify_roles
from stage_major_compare import readback,OBS
P=pathlib.Path
R=P(sys.argv[1]);label=sys.argv[2];CODE_HEAD=sys.argv[3];CODE_TREE=sys.argv[4]
CONTRACT=R/sys.argv[7];HIST=sys.argv[8]
REAL=R/'real'/label;EV=REAL/'evidence'
plan_path=REAL/'plan.json';plan=read_json(plan_path);cfg=read_json(CONTRACT/'config.json')
require(sha(plan_path)==sys.argv[5] and sha(CONTRACT/'config.json')==sys.argv[6],'sealed pins')
d=plan_duration(plan);ms,mb=d['max_seconds'],d['max_bytes']
require(plan['format']=='stage-major-admitted/1' and d['profile']=='long-360','admitted long plan')
require(1<=len(plan['tracks'])<=3,'at most three admitted tracks')
out={'format':'stage-major-admitted-operator-readback/1','label':label,'plan_sha256':sys.argv[5],'config_sha256':sys.argv[6],'code_head':CODE_HEAD,'code_tree':CODE_TREE,'arms':{},'acceptedClaims':0,
     'duration_profile':d,'track_ids':[t['id'] for t in plan['tracks']],
     'scope':'the admitted real contents (whole songs, private) processed under long-360; candidate artifacts with acceptedClaims=0; not accuracy, CER, real-song quality or pipeline acceptance; whole-arm ratio only, component ratios neither added nor multiplied; the comparison with the historical original-path ledger is a consistency observation, not a quality claim'}
invocations=set()
def roles_from_ledger(root):
    with contextlib.closing(sqlite3.connect((root/'orchestration.sqlite').as_uri()+'?mode=ro',uri=True)) as con:
        require(con.execute('PRAGMA integrity_check').fetchone()[0]=='ok','ledger integrity')
        rows=con.execute('SELECT ordinal,name,receipt FROM phase ORDER BY ordinal').fetchall()
        require([r[:2] for r in rows]==list(enumerate(p for p,_,_ in PHASES)),'phase rows')
        roles={};sealed={t['id']:t['sha256'] for t in plan['tracks']}
        for ordinal,_,receipt in rows:
            r=json.loads(receipt);require(r['plan']==digest(plan),'receipt plan')
            for sid,inp in r['inputs'].items():
                if ordinal==0:roles[sid]={}
                for k,v in inp.items():
                    if k=='source':
                        # The admitted source is bound by the plan's track pin and the admission receipt, not produced by a phase; its name is opaque with a container suffix.
                        require(isinstance(v,dict) and v.get('sha256')==sealed[sid] and isinstance(v.get('path'),str) and v['path'].startswith(sid+'/source.'),'source binding: '+sid)
                    else:
                        require(roles[sid].get(k)==v,'dependency binding: %s/%s'%(sid,k))
                roles[sid].update(r['outputs'][sid])
                if 'source' in inp:roles[sid].setdefault('source',inp['source'])   # only phases that read the source carry it
    return roles
for arm in ('stage-major','original-isolated'):
    ev=EV/arm;rp=ev/'report.json';rep=read_json(rp)
    require(rep['format']=='stage-major-arm-report/1' and rep['arm']==arm and rep['status']=='DONE' and rep['measured'] is True and rep['acceptedClaims']==0,'arm report')
    require(rep['plan_sha256']==sys.argv[5] and rep['config_sha256']==sys.argv[6] and rep['plan']==digest(plan) and rep['git']['head']==CODE_HEAD and rep['git']['tree']==CODE_TREE,'arm binding')
    guards=[json.loads(l) for l in (ev/'guards.jsonl').read_text().splitlines() if l.strip()]
    require(all(not g['conflicts'] for g in guards) and len(guards)>=14,'guards without conflict')   # 3 post-acquire + before/after 7 phases + completion
    require(all(s['gpu'][0]['memory_used_mib']==0 or g['phase'] in ('demucs','omni','whisper') for g in guards for s in [g['snapshot']]),'gpu idle outside model phases')
    root=P(rep['root']);tracks=readback(root,plan)   # completion binding recomputed from the ledger and artifact bytes
    roles=roles_from_ledger(root);tel={t['phase']:t for t in rep['phases']};phases=[]
    for name,_,_ in PHASES:
        w=root/('phase-'+name)
        for f in ('request.json','child-result.json','child-timing.json','supervision.json','manager-launch.json','manager-start.json','manager-end.json','manager-retired.json','cgroup-start.json','cgroup-observed.json','resource-samples.jsonl','child-stdout.txt','child-stderr.txt'):
            require((w/f).is_file(),'evidence file missing: %s/%s'%(name,f))
        req=read_json(w/'request.json');res=w/'child-result.json';sup=read_json(w/'supervision.json');tm=read_json(w/'child-timing.json')
        require(req['arm']==arm and req['plan']==sys.argv[5] and req['config_sha256']==sys.argv[6] and req['runtime']==plan['phase_runtime'][name] and req['limits']==cfg['limits'][name],'request binding')
        require(sup['request_sha256']==sha(w/'request.json') and sup['result_sha256']==sha(res) and tm['result_sha256']==sha(res) and tm['request_sha256']==sha(w/'request.json'),'supervision/timing binding')
        v=sup['invocation_id'];require(len(v)==32 and int(v,16)>0 and v not in invocations,'invocation distinct nonzero');invocations.add(v)
        require(sup['exit_code']==0 and sup['result']=='success' and sup['main_pid']==0 and sup['control_pid']==0 and sup['active_state']=='inactive' and sup['swap_peak']==0 and 0<sup['memory_peak']<=req['limits']['memory_max'],'terminal and peaks')
        require(sup['effective_limits']==req['limits'] and sup['invocation_id']==tel[name]['invocation_id'] and tel[name]['memory_peak']==sup['memory_peak'],'report equals raw supervision')
        # The invocation is bound by the record taken before the stop; the
        # record taken after it belongs to an unloaded unit and carries no
        # invocation (seen as an empty InvocationID on all fourteen children).
        z=read_json(w/'manager-end.json');require(z['InvocationID']==v and z['ActiveState'] in ('inactive','active') and z['SubState'] in ('exited','dead') and z['MainPID']=='0' and z['ControlPID']=='0' and z['Result']=='success','manager end')
        retired=read_json(w/'manager-retired.json');require(retired['ActiveState']=='inactive' and retired['SubState']=='dead' and retired['MainPID']=='0' and retired['ControlPID']=='0','retired inactive')
        samples=[json.loads(l) for l in (w/'resource-samples.jsonl').read_text().splitlines() if l.strip()]
        alive=[s for s in samples if s.get('alive')];require(alive and all(all(s['limits'][k]==req['limits'][k] for k in ('memory_max','memory_swap_max','tasks_max')) for s in alive),'effective limits read while alive and equal to the request')
        require(all(isinstance(s.get('anon'),int) and isinstance(s.get('file'),int) for s in alive),'anon and file typed in every live sample: '+name)
        gpu=name in ('demucs','omni','whisper');g=[s for s in samples if 'gpu_memory_used_mib' in s];require(bool(g)==gpu,'whole-device samples only in model phases')
        pt=tm.get('phase_timing') or {}
        peak=lambda k:max(s[k] for s in alive if isinstance(s.get(k),int))
        phases.append({'phase':name,'invocation_id':v,'unit_wall_ns':tel[name]['unit_wall_ns'],'adapter_wall_ns':tel[name]['adapter_wall_ns'],'child_wall_ns':tm['wall_ns'],'pin_verify_ns':tm['verify_pre_ns']+tm['verify_post_ns'],'phase_ns':tm['phase_ns'],
            'cpu_time_ns':tel[name]['cpu_usage_usec']*1000,'children_cpu_s':tm['cpu_children_s'],'memory_peak':sup['memory_peak'],'ru_maxrss_self_kib':tm['ru_maxrss_self_kib'],'ru_maxrss_children_kib':tm['ru_maxrss_children_kib'],
            'alive_samples':len(alive),'alive_memory_current_peak':peak('memory_current'),'alive_anon_peak':peak('anon'),'alive_file_peak':peak('file'),'alive_pids_peak':peak('pids_current'),'tree_bytes_peak':peak('tree_bytes'),
            'whole_device_gpu_memory_peak_mib':tel[name]['gpu_memory_peak_mib'],'whole_device_gpu_util_max_pct':tel[name]['gpu_util_max_pct'],'gpu_samples':len(g),
            'model_load_count':pt.get('model_load_count'),'model_load_ns':pt.get('model_load_ns'),'apply_ns':pt.get('apply_ns'),'infer_ns':pt.get('infer_ns'),'worker_calls':pt.get('worker_calls'),'cuda_allocator':pt.get('cuda'),'instrumented':pt.get('instrumented'),
            'stderr_bytes':(w/'child-stderr.txt').stat().st_size})
    for sid,r in roles.items():verify_roles(r,root,ms,mb,source_pcm=False)   # every artifact rehashed under the long plan's own caps; the admitted sources are not PCM
    out['arms'][arm]={'report_sha256':sha(rp),'wall_ns':rep['wall_ns'],'driver_wall_ns':rep['driver_wall_ns'],'root_bytes':rep.get('root_bytes'),'guards':len(guards),'tracks':tracks,'phases':phases,
                      'roles':{sid:{k:a['sha256'] for k,a in r.items()} for sid,r in roles.items()},'ledger':str(root/'orchestration.sqlite')}
A,B=out['arms']['stage-major'],out['arms']['original-isolated']
equal_roles={sid:{k:A['roles'][sid].get(k)==B['roles'][sid].get(k) for k in A['roles'][sid]} for sid in A['roles']}
out['cross_arm']={'artifact_roles_equal':equal_roles,'all_15_roles_equal':all(all(v.values()) for v in equal_roles.values()) and all(len(v)==15 for v in equal_roles.values()),'observations_10_equal':A['tracks']==B['tracks']}
out['whole_arm']={'stage_major_wall_ns':A['wall_ns'],'original_isolated_wall_ns':B['wall_ns'],'ratio_baseline_over_candidate':B['wall_ns']/A['wall_ns'],'reduction_pct':100*(1-A['wall_ns']/B['wall_ns'])}
out['status']='READBACK_CONSISTENT' if out['cross_arm']['all_15_roles_equal'] and out['cross_arm']['observations_10_equal'] else 'READBACK_CONSISTENT_OUTPUTS_DIFFER'
# the historical consistency observation (#226 condition 7 amendment): stage payloads by (content hash, stage name), a consistency observation only
def ro(p):return sqlite3.connect('file:'+str(P(p).resolve())+'?mode=ro&immutable=1',uri=True)
def stages(db):return {(c,n):(i,p) for c,n,i,p in db.execute('SELECT content_sha,name,identity,payload FROM stage')}
def bindings(db):return {(c,n):b for c,n,b in db.execute('SELECT content_sha,name,payload_sha256 FROM stage_binding')}
def keydiff(a,b):
    try:pa,pb=json.loads(a),json.loads(b)
    except ValueError:return ['<not json>']
    if not isinstance(pa,dict) or not isinstance(pb,dict):return ['<not an object>'] if pa!=pb else []
    return sorted({k for k in set(pa)|set(pb) if pa.get(k)!=pb.get(k)})
h=ro(HIST);H=stages(h);HB=bindings(h);hist={'integrity':h.execute('PRAGMA integrity_check').fetchone()[0],'stage_rows':len(H),'sources':h.execute('SELECT count(*) FROM source').fetchone()[0],'completions':h.execute('SELECT count(*) FROM completion').fetchone()[0],'arms':{}}
for arm in ('stage-major','original-isolated'):
    db=ro(out['arms'][arm]['ledger']);S=stages(db);SB=bindings(db);per={};keys={}
    for n in sorted({k[1] for k in H}|{k[1] for k in S}):
        hk=[k for k in H if k[1]==n];both=[k for k in hk if k in S];diff=[k for k in both if H[k][1]!=S[k][1]]
        per[n]={'historical':len(hk),'arm':sum(1 for k in S if k[1]==n),'compared':len(both),'payload_equal':len(both)-len(diff),'payload_sha256_equal':sum(1 for k in both if HB.get(k)==SB.get(k)),'identity_equal':sum(1 for k in both if H[k][0]==S[k][0])}
        if diff:keys[n]={x:sum(1 for k in diff if x in keydiff(H[k][1],S[k][1])) for x in sorted({y for k in diff for y in keydiff(H[k][1],S[k][1])})}
    hist['arms'][arm]={'stages':per,'unequal_payload_differing_keys':keys};db.close()
h.close()
tot=lambda a:{k:sum(v[k] for v in a['stages'].values()) for k in ('compared','payload_equal','payload_sha256_equal','identity_equal')}
out['historical']={'stage_rows':hist['stage_rows'],'sources':hist['sources'],'completions':hist['completions'],'integrity':hist['integrity'],
                   'per_stage':{arm:hist['arms'][arm]['stages'] for arm in hist['arms']},'unequal_payload_differing_keys':{arm:hist['arms'][arm]['unequal_payload_differing_keys'] for arm in hist['arms']},'totals':{arm:tot(hist['arms'][arm]) for arm in hist['arms']}}
p=EV/'readback.json';p.write_text(canonical(out),encoding='utf-8');p.chmod(0o600)
print(canonical({'status':out['status'],'readback':str(p),'readback_sha256':sha(p),'all_15_roles_equal':out['cross_arm']['all_15_roles_equal'],'observations_10_equal':out['cross_arm']['observations_10_equal'],'invocations':len(invocations),'whole_arm':out['whole_arm'],'duration_profile':d,'tracks':len(plan['tracks']),'historical':out['historical']}))
for arm in ('stage-major','original-isolated'):
    for ph in out['arms'][arm]['phases']:
        print(arm,'%-8s unit=%dms child=%dms cpu=%dms pin=%dms peak=%dMiB(anon %d file %d) pids=%s disk=%dMiB gpu_dev_peak=%sMiB util_max=%s loads=%s model_load=%s apply/infer=%s cuda_alloc=%s stderr=%dB'%(ph['phase'],ph['unit_wall_ns']//10**6,ph['child_wall_ns']//10**6,ph['cpu_time_ns']//10**6,ph['pin_verify_ns']//10**6,ph['memory_peak']>>20,ph['alive_anon_peak']>>20,ph['alive_file_peak']>>20,ph['alive_pids_peak'],ph['tree_bytes_peak']>>20,ph['whole_device_gpu_memory_peak_mib'],ph['whole_device_gpu_util_max_pct'],ph['model_load_count'],None if ph['model_load_ns'] is None else ph['model_load_ns']//10**6,([x//10**6 for x in ph['apply_ns']] if ph['apply_ns'] else [(y['track'],y['infer_ns']//10**6) for y in ph['infer_ns']] if ph['infer_ns'] else [(c['track'],c['worker_wall_ns']//10**6) for c in ph['worker_calls']] if ph['worker_calls'] else None),(ph['cuda_allocator'] or {}).get('max_memory_allocated_bytes'),ph['stderr_bytes']))
