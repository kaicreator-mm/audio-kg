"""Recompute every figure of the e2e-r23-3 document section from the evidence
files. Any failed assertion means the text is wrong. Read-only."""
import json,pathlib,sys
D=pathlib.Path(sys.argv[1]);L='e2e-r23-3'
def load(p):return json.loads(p.read_bytes())
R={a:load(D/'evidence'/(L+'-'+a)/'report.json') for a in ('stage-major','original-isolated')}
P={a:{p['phase']:p for p in R[a]['phases']} for a in R}
def near(x,y,tol):assert abs(x-y)<=tol,(x,y)
# whole arm
near(R['stage-major']['wall_ns']/1e9,119.13,0.005);near(R['original-isolated']['wall_ns']/1e9,128.23,0.005)
c=load(D/'evidence'/(L+'-compare.json'));assert c['status']=='PAIRED_EXACT_CANDIDATE_ONLY' and c['tracks']==2
cl=[json.loads(l) for l in (D/'evidence'/(L+'-04-compare.log')).read_text().splitlines() if l.strip().startswith('{')][-1]
assert cl['status']=='PAIRED_EXACT_CANDIDATE_ONLY' and cl['role_differences'] is None and cl['error'] is None and cl['ratio']==c['ratio'],cl
near(c['ratio'],1.076,0.0005);near(100*(1-c['candidate_wall_ns']/c['baseline_wall_ns']),7.1,0.05)
# table: unit wall (2 decimals), cpu time (2), peak MiB, gpu peak MiB, util, loads
T={'cpu':((5.35,4.92),(5.10,5.00),(351,371),(None,None),(None,None)),
   'prepare':((0.52,0.53),(0.53,0.55),(65,63),(None,None),(None,None)),
   'demucs':((15.92,15.81),(14.87,15.37),(4558,1155),(1157,1157),(1,2)),
   'stem_cpu':((3.08,3.06),(3.33,3.31),(200,192),(None,None),(None,None)),
   'omni':((18.70,18.71),(17.54,18.22),(6083,5666),(3097,2973),(1,2)),
   'whisper':((69.02,78.98),(68.59,78.56),(8303,8584),(10159,10159),(1,2)),
   'finalize':((0.59,0.60),(0.57,0.58),(36,38),(None,None),(None,None))}
UTIL={'demucs':(95,95),'omni':(52,89),'whisper':(90,100)}
for ph,(w,cu,mp,gp,ld) in T.items():
    for i,a in enumerate(('stage-major','original-isolated')):
        p=P[a][ph]
        near(round(p['unit_wall_ns']/1e9,2),w[i],0.005,);near(round(p['cpu_usage_usec']/1e6,2),cu[i],0.005)
        assert p['memory_peak']>>20==mp[i],(ph,a,p['memory_peak']>>20,mp[i]);assert p['swap_peak']==0
        if gp[i] is None:assert p['gpu_memory_peak_mib'] is None and p['gpu_samples']==0,(ph,a)
        else:assert p['gpu_memory_peak_mib']==gp[i] and p['gpu_util_max_pct']==UTIL[ph][i],(ph,a,p['gpu_memory_peak_mib'],p['gpu_util_max_pct'])
        pt=p['child_timing'].get('phase_timing') or {}
        if ld[i] is None:assert pt.get('model_load_count') is None,(ph,a)
        else:assert pt['model_load_count']==ld[i],(ph,a,pt.get('model_load_count'))
        sup=load(D/'runs'/(L+'-'+a)/('phase-'+ph)/'supervision.json')
        assert p['child_returncode']==0 and sup['main_pid']==0 and sup['control_pid']==0 and sup['active_state']=='inactive' and sup['invocation_id']==p['invocation_id'] and sup['memory_peak']==p['memory_peak']
for i,a in enumerate(('stage-major','original-isolated')):
    su=sum(P[a][x]['unit_wall_ns'] for x in T)/1e9;sc=sum(P[a][x]['cpu_usage_usec'] for x in T)/1e6
    near(round(su,2),(113.18,122.62)[i],0.005);near(round(sc,2),(110.54,121.58)[i],0.005)
    assert max(P[a][x]['memory_peak'] for x in T)>>20==(8303,8584)[i];assert (max(P[a][x]['tree_bytes_peak'] for x in T)>>20)==104
# inside the candidate child
ct=P['stage-major'];pt=lambda ph:ct[ph]['child_timing']['phase_timing']
near(ct['cpu']['child_timing']['phase_ns']/1e9,4.82,0.005);near((ct['cpu']['child_timing']['verify_pre_ns']+ct['cpu']['child_timing']['verify_post_ns'])/1e9,0.09,0.005)
near(pt('prepare')['tracks'][0]['transcode_ns']/1e6,51,0.5);near(pt('prepare')['tracks'][1]['transcode_ns']/1e6,62,0.5)
near(pt('demucs')['model_load_ns']/1e9,0.37,0.005);near(pt('demucs')['apply_ns'][0]/1e9,1.64,0.005);near(pt('demucs')['apply_ns'][1]/1e9,3.24,0.005);assert pt('demucs')['cuda']['max_memory_allocated_bytes']==628764672
s=pt('stem_cpu')['tracks'];near(s[0]['pitch_ns']/1e9,1.20,0.005);near(s[1]['pitch_ns']/1e9,0.32,0.005);near(s[0]['arrangement_ns']/1e9,0.22,0.005);near(s[1]['arrangement_ns']/1e9,0.43,0.005)
near(pt('omni')['model_load_ns']/1e9,11.08,0.005);near(pt('omni')['infer_ns'][0]['infer_ns']/1e9,0.34,0.005);near(pt('omni')['infer_ns'][1]['infer_ns']/1e9,0.64,0.005);assert pt('omni')['cuda']['max_memory_allocated_bytes']==2451570176
near(pt('whisper')['model_load_ns']/1e9,13.05,0.005);near(pt('whisper')['infer_ns'][0]['infer_ns']/1e9,10.49,0.005);near(pt('whisper')['infer_ns'][1]['infer_ns']/1e9,39.91,0.005);assert pt('whisper')['cuda']['max_memory_allocated_bytes']==9407024640
f=pt('finalize')['tracks'];near(f[0]['semantic_validation_ns']/1e6,1.0,0.06);near(f[1]['semantic_validation_ns']/1e6,2.3,0.06)
# baseline worker processes
bt=P['original-isolated'];bpt=lambda ph:bt[ph]['child_timing']['phase_timing']
def workers(ph):
    w=bpt(ph)['worker_calls'];return [(x['track'],x.get('wall_ns',x.get('worker_wall_ns'))/1e9) for x in w]
for ph,exp in (('demucs',(6.13,9.24)),('omni',(9.29,9.19)),('whisper',(24.42,54.33))):
    w=workers(ph);print(ph,'baseline workers',w);near(w[0][1],exp[0],0.005);near(w[1][1],exp[1],0.005)
# reading bullets
near((P['original-isolated']['whisper']['unit_wall_ns']-ct['whisper']['unit_wall_ns'])/1e9,9.96,0.005)
near((P['original-isolated']['cpu']['unit_wall_ns']-ct['cpu']['unit_wall_ns'])/1e9,-0.43,0.005)
near((P['original-isolated']['demucs']['unit_wall_ns']-ct['demucs']['unit_wall_ns'])/1e9,-0.11,0.005)
near(ct['whisper']['unit_wall_ns']/R['stage-major']['wall_ns']*100,58,0.6)
SETTLE={}
for a in R:
    g=[json.loads(l) for l in (D/'evidence'/(L+'-'+a)/'guards.jsonl').read_text().splitlines() if l.strip()]
    assert len(g)==19 and not any(x['conflicts'] for x in g)
    st=[(x['phase'],x['when'],[y['utilization_pct'][0] for y in x['gpu_samples']]) for x in g if len(x.get('gpu_samples') or [])>1]
    assert all(y['memory_used_mib']==[0] and y['compute_apps']==0 for x in g for y in x['gpu_samples'])
    print(a,'settled',st)
    SETTLE[a]=[(p,w,u) for p,w,u in st]
assert SETTLE['original-isolated']==[('omni','after',[39,0]),('whisper','after',[95,0])] and SETTLE['stage-major']==[('demucs','after',[21,0]),('omni','after',[39,0]),('whisper','after',[7,71,0])],SETTLE
inv=set()
for a in R:
    for ph,p in P[a].items():
        assert p['invocation_id'] not in inv;inv.add(p['invocation_id'])
        rows=[json.loads(l) for l in (D/'runs'/(L+'-'+a)/('phase-'+ph)/'resource-samples.jsonl').read_text().splitlines() if l.strip()]
        assert not any('cgroup_vanished' in r for r in rows);alive=[r for r in rows if r.get('alive')]
        assert all(all(r['limits'][k]==p['effective_limits'][k] for k in ('memory_max','memory_swap_max','tasks_max')) for r in alive)
assert len(inv)==14
rb=load(D/'evidence'/(L+'-readback.json'));assert rb['status']=='READBACK_CONSISTENT' and rb['cross_arm']['all_15_roles_equal'] and rb['cross_arm']['observations_10_equal']
ob=json.loads((D/'evidence'/(L+'-operator-readback.json')).read_text().splitlines()[0]);assert ob['readback_sha256']=='93d5fdc55d399229fb9dea313c047b20907d8366e30353d8bc4d0da34f0e672c';assert ob['status']=='READBACK_CONSISTENT' and ob['invocations']==14
n=sum(1 for x in D.rglob('*') if x.is_file());print('files',n);assert n==254,n
# e2e-r23-2 comparison figures quoted
old=pathlib.Path(sys.argv[2]);o=load(old/'evidence/e2e-r23-2-stage-major/report.json');ow=[p for p in o['phases'] if p['phase']=='whisper'][0];assert ow['memory_peak']==6945890304;near(ow['memory_peak']/1048576,6624.1,0.02)
od=[p for p in o['phases'] if p['phase']=='demucs'][0];assert od['memory_peak']>>20==1134,od['memory_peak']>>20
# overhead table: candidate child wall (wrapper) minus measured model work; baseline worker walls minus the candidate's measured work for that track
OV={'demucs':((10.98,4.48,6.00,10.48,0.50)),'omni':((17.66,8.95,8.55,17.50,0.16)),'whisper':((18.56,13.93,14.42,28.34,-9.79))}
for ph,(co,w1,w2,bo,d) in OV.items():
    c=ct[ph];b=bt[ph];cpt=c['child_timing']['phase_timing'];bpt_=b['child_timing']['phase_timing']
    work=cpt['apply_ns'] if ph=='demucs' else [x['infer_ns'] for x in cpt['infer_ns']]
    near(round((c['child_wall_ns']-sum(work))/1e9,2),co,0.005)
    bw=[x['worker_wall_ns']/1e9 for x in bpt_['worker_calls']]
    near(round(bw[0]-work[0]/1e9,2),w1,0.005);near(round(bw[1]-work[1]/1e9,2),w2,0.005);near(round(sum(bw)-sum(work)/1e9,2),bo,0.005)
    near(round(co-bo,2),d,0.011)
    assert bw[0]+bw[1]<=b['child_wall_ns']/1e9 and abs(bw[0]+bw[1]-b['child_wall_ns']/1e9)<0.4,(ph,bw,b['child_wall_ns']/1e9)   # sequential: the sum of worker walls is the child wall
    if ph!='demucs':near(round(cpt['verify_ns']/1e9,2),{'omni':5.51,'whisper':4.84}[ph],0.005)
print('OVERHEAD TABLE RECOMPUTED; worker walls sum to the child wall (sequential)')
print('ALL FIGURES OF THE SECTION RECOMPUTED FROM THE EVIDENCE')
