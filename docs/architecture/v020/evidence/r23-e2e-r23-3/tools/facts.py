"""Read-only paired-run facts from the kept evidence (reports, supervision,
guards, comparison). No database needed. Usage: akg-e2e3-facts.py <evidence dir> <label>
Prints one block per arm and the comparison; numbers come from the files only."""
import json,sys,pathlib
E=pathlib.Path(sys.argv[1]);L=sys.argv[2]
def load(p):return json.loads(p.read_bytes())
arms=('stage-major','original-isolated')
for arm in arms:
    ev=E/'evidence'/(L+'-'+arm);r=load(ev/'report.json')
    print('ARM %s status=%s wall=%.2fs driver=%.2fs error=%s root_bytes=%s git=%s'%(arm,r['status'],r['wall_ns']/1e9,r['driver_wall_ns']/1e9,r.get('error'),r.get('root_bytes'),(r.get('git') or {}).get('head')))
    g=[json.loads(l) for l in (ev/'guards.jsonl').read_text().splitlines() if l.strip()]
    print('  guards=%d conflicts=%s settled=%s'%(len(g),sorted({c for x in g for c in x['conflicts']}),[(x['phase'],x['when'],[y['utilization_pct'] for y in x['gpu_samples']]) for x in g if len(x.get('gpu_samples') or [])>1]))
    tu=tc=0;mm=0;mg=0;mt=0
    for p in r['phases']:
        t=p['child_timing'];pt=t.get('phase_timing') or {}
        uw=p['unit_wall_ns'];cu=p['cpu_usage_usec'];tu+=uw;tc+=cu;mm=max(mm,p['memory_peak']);mg=max(mg,p.get('gpu_memory_peak_mib') or 0);mt=max(mt,p.get('tree_bytes_peak') or 0)
        print('  %-9s unit=%8.3fs child=%8.3fs cpu=%7.2fs (child user %.2f sys %.2f) peak=%5dMiB alive=%3d swap=%d gpu=%sMiB/%s%% tree=%dMiB loads=%s pids=%d inv=%s'%(p['phase'],uw/1e9,t['wall_ns']/1e9,cu/1e6,p.get('children_user_s',0),p.get('children_system_s',0),p['memory_peak']>>20,p['alive_samples'],p['swap_peak'],p.get('gpu_memory_peak_mib'),p.get('gpu_util_max_pct'),(p.get('tree_bytes_peak') or 0)>>20,pt.get('model_load_count'),p['pids_peak'],(p.get('invocation_id') or '')[:8]))
        print('      timing: %s'%json.dumps(pt,separators=(',',':'))[:700])
    print('  TOTAL unit_wall_sum=%.2fs cpu_sum=%.2fs max_host_peak=%dMiB max_gpu_device=%sMiB max_tree=%dMiB'%(tu/1e9,tc/1e6,mm>>20,mg,mt>>20))
    runs=E/'runs'/(L+'-'+arm)
    van=[]
    for d in sorted(x for x in runs.iterdir() if x.name.startswith('phase-')):
        s=d/'supervision.json'
        if not s.is_file():print('  dir %s: no supervision.json (phase not accepted)'%d.name);continue
        z=load(s);sup=z.get('supervision',z)
        rs=d/'resource-samples.jsonl';rows=[json.loads(l) for l in rs.read_text().splitlines() if l.strip()] if rs.is_file() else []
        v=[x for x in rows if 'cgroup_vanished' in x]
        if v:van.append((d.name[6:],len(v),v[0].get('cgroup_vanished')))
        alive=[x for x in rows if x.get('alive')]
        lim_ok=all(all(x['limits'][k]==sup['effective_limits'][k] for k in ('memory_max','memory_swap_max','tasks_max')) for x in alive)
        print('  %-9s rows=%d alive=%d gpu_rows=%d vanished=%d limits_equal_all_alive=%s unit=%s'%(d.name[6:],len(rows),len(alive),sum(1 for x in rows if 'gpu_memory_used_mib' in x),len(v),lim_ok,sup.get('unit','')[-16:] if isinstance(sup.get('unit'),str) else None))
    if van:print('  CGROUP_VANISHED',van)
    print('  files_in_run_dir=%d files_in_evidence_dir=%d'%(sum(1 for _ in runs.rglob('*') if _.is_file()),sum(1 for _ in ev.rglob('*') if _.is_file())))
c=E/'evidence'/(L+'-compare.json')
if c.is_file():
    z=load(c);print('COMPARE',json.dumps({k:(v if not isinstance(v,(list,dict)) or len(json.dumps(v))<600 else type(v).__name__+':'+str(len(v))) for k,v in z.items()},separators=(',',':'))[:2400])
else:print('COMPARE missing')
