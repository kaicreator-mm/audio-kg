"""Operator readback of the paired <=120 s run at the integration head (admission condition 8
of audio-kg #232, second form).

Independent of the children's and the entry's own claims as far as files
allow: every number below is recomputed from the sealed plan, the arm roots
and the raw supervision and sample files. Read-only. Candidate artifacts only;
acceptedClaims=0. Torch allocator peaks are process-local, never device
figures. Component speedups are neither added nor multiplied.
The plan's own duration profile bounds every artifact check.

Second form. The first form (akg-long-readback.py, sha256 e75fb507...) was
made for the long-duration batch and pinned by the admission together with
this contract; run on this batch it stopped at its plan check with
`ValueError: long plan` before reading any arm (its log is kept as
readback-stdout.log): it requires the long-360 profile and the two long
fixture hashes, and this batch was made under contract-120 (standard-120,
the 4 s and 96 s tracks). This form differs from the pinned one only in the
plan-specific constants (the profile, the two sealed track hashes, the scope
text, this docstring and one comment) and in the `readback_tool` field. It is
derived by a recorded patch with asserted anchors; whether its readback stands
is for the actual-result review to judge.
  argv: <research dir> <label> <code head> <code tree> <plan sha> <config sha> <contract dir name>
"""
import contextlib,json,hashlib,pathlib,sqlite3,sys
sys.path.insert(0,sys.argv[1].rstrip('/')+'/repo/tools/music-analysis/research')
from stage_major import PHASES,STEMS,WAV,read_json,sha,require,canonical,digest,plan_duration,verify_roles
from stage_major_compare import readback,OBS
P=pathlib.Path
R=P(sys.argv[1]);label=sys.argv[2];CODE_HEAD=sys.argv[3];CODE_TREE=sys.argv[4]
CONTRACT=R/sys.argv[7]
EV=R/'e2e'/'evidence'
plan=read_json(CONTRACT/'plan.json');cfg=read_json(CONTRACT/'config.json')
require(sha(CONTRACT/'plan.json')==sys.argv[5] and sha(CONTRACT/'config.json')==sys.argv[6],'sealed pins')
d=plan_duration(plan);ms,mb=d['max_seconds'],d['max_bytes']
require(plan['format']=='stage-major-synthetic/2' and d['profile']=='standard-120','standard-120 plan')
require([(t['id'],t['sha256']) for t in plan['tracks']]==[('synthetic-a','7d71410533945bcdcebec234f41771ce4abde777ca56e52db072a8a1ece9a63e'),('synthetic-b','dc1ed2c37f686f2392fb4f789277f2e20448e0fffceaafd2b56fcf847150c5e5')],'sealed <=120 s tracks')
out={'format':'stage-major-e2e-operator-readback/2','label':label,'plan_sha256':sys.argv[5],'config_sha256':sys.argv[6],'code_head':CODE_HEAD,'code_tree':CODE_TREE,'arms':{},'acceptedClaims':0,
     'duration_profile':d,'track_ids':[t['id'] for t in plan['tracks']],
     'scope':'two synthetic <=120 s tracks (4 s and 96 s, synthetic-a and synthetic-b of the sealed fixture manifest of the integration head) processed whole under standard-120; candidate artifacts; not accuracy, real songs or pipeline acceptance; whole-arm ratio only, component ratios neither added nor multiplied; first paired GPU run at this head',
     'readback_tool':'akg-120-readback.py, second form: the pinned akg-long-readback.py (e75fb507...) refused the standard-120 plan at its long-plan check before reading any arm'}
invocations=set();ART8=('separation_input','bass','drums','other','vocals','vocal16','asr_omni_raw','asr_whisper_raw')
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
                        # The sealed fixture is bound by the plan's track pin, not produced by a phase.
                        require(isinstance(v,dict) and v.get('sha256')==sealed[sid] and v.get('path')==sid+'/source.wav','source binding: '+sid)
                    else:
                        require(roles[sid].get(k)==v,'dependency binding: %s/%s'%(sid,k))
                roles[sid].update(r['outputs'][sid])
                if 'source' in inp:roles[sid].setdefault('source',inp['source'])   # only phases that read the source carry it
    return roles
for arm in ('stage-major','original-isolated'):
    ev=EV/(label+'-'+arm);rp=ev/'report.json';rep=read_json(rp)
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
    for sid,r in roles.items():verify_roles(r,root,ms,mb)   # every artifact rehashed under the plan's own caps
    out['arms'][arm]={'report_sha256':sha(rp),'wall_ns':rep['wall_ns'],'driver_wall_ns':rep['driver_wall_ns'],'root_bytes':rep.get('root_bytes'),'guards':len(guards),'tracks':tracks,'phases':phases,
                      'roles':{sid:{k:a['sha256'] for k,a in r.items()} for sid,r in roles.items()}}
A,B=out['arms']['stage-major'],out['arms']['original-isolated']
equal_roles={sid:{k:A['roles'][sid].get(k)==B['roles'][sid].get(k) for k in A['roles'][sid]} for sid in A['roles']}
out['cross_arm']={'artifact_roles_equal':equal_roles,'all_15_roles_equal':all(all(v.values()) for v in equal_roles.values()) and all(len(v)==15 for v in equal_roles.values()),'observations_10_equal':A['tracks']==B['tracks'],'track_rows':A['tracks']}
out['whole_arm']={'stage_major_wall_ns':A['wall_ns'],'original_isolated_wall_ns':B['wall_ns'],'ratio_baseline_over_candidate':B['wall_ns']/A['wall_ns'],'reduction_pct':100*(1-A['wall_ns']/B['wall_ns'])}
out['status']='READBACK_CONSISTENT' if out['cross_arm']['all_15_roles_equal'] and out['cross_arm']['observations_10_equal'] else 'READBACK_CONSISTENT_OUTPUTS_DIFFER'
p=EV/(label+'-readback.json');p.write_text(canonical(out),encoding='utf-8')
print(canonical({'status':out['status'],'readback':str(p),'readback_sha256':sha(p),'all_15_roles_equal':out['cross_arm']['all_15_roles_equal'],'observations_10_equal':out['cross_arm']['observations_10_equal'],'invocations':len(invocations),'whole_arm':out['whole_arm'],'duration_profile':d}))
for arm in ('stage-major','original-isolated'):
    for ph in out['arms'][arm]['phases']:
        print(arm,'%-8s unit=%dms child=%dms cpu=%dms pin=%dms peak=%dMiB(anon %d file %d) pids=%s disk=%dMiB gpu_dev_peak=%sMiB util_max=%s loads=%s model_load=%s apply/infer=%s cuda_alloc=%s stderr=%dB'%(ph['phase'],ph['unit_wall_ns']//10**6,ph['child_wall_ns']//10**6,ph['cpu_time_ns']//10**6,ph['pin_verify_ns']//10**6,ph['memory_peak']>>20,ph['alive_anon_peak']>>20,ph['alive_file_peak']>>20,ph['alive_pids_peak'],ph['tree_bytes_peak']>>20,ph['whole_device_gpu_memory_peak_mib'],ph['whole_device_gpu_util_max_pct'],ph['model_load_count'],None if ph['model_load_ns'] is None else ph['model_load_ns']//10**6,([x//10**6 for x in ph['apply_ns']] if ph['apply_ns'] else [(y['track'],y['infer_ns']//10**6) for y in ph['infer_ns']] if ph['infer_ns'] else [(c['track'],c['worker_wall_ns']//10**6) for c in ph['worker_calls']] if ph['worker_calls'] else None),(ph['cuda_allocator'] or {}).get('max_memory_allocated_bytes'),ph['stderr_bytes']))
