"""Evidence-bound advisory lookup, not a dispatch contract."""
import argparse,json
import timing as t
import workflows as w

def build(r):
    if (r['base_head'],r['scope'],r['quality'],r['execution_authority'])!=(t.BASE,'GENERATED_FIXTURES_ONLY','NOT_ASSESSED',False):raise ValueError('scope')
    for k,p in [('source_sha256',t.HERE/'timing.py'),('catalog_sha256',w.ROOT/'CAPABILITIES.json'),('association_sha256',w.ROOT/'ASSOCIATIONS.json')]:
        if r[k]!=w.sha(p.read_bytes()):raise ValueError('stale '+k)
    lab=t.Lab()
    if len(r['cases'])!=7 or len(r['calls'])!=36:raise ValueError('coverage')
    for i,c in enumerate(r['calls']):
        row=lab.related[c['candidate']]
        if c['stage']!=i or c['source']!=row['source'] or c['catalog_entry_sha256']!=row['catalog_entry_sha256'] or c['execution_authority'] is not False:raise ValueError('call provenance')
    for i,c in enumerate(r['cases']):
        if c['case']!=f'timing-{i}':raise ValueError('case identity')
        a=c['adaptive']
        if i in (4,6):
            if a['status']!='ABSTAIN' or a['output']!=c['input'] or any(q['case']==c['case'] for q in r['calls']):raise ValueError('refusal')
        elif a['status'] not in ('RENDERED','IDENTITY') or a['core_exact'] is not True or a['seam_neighbor_exact'] is not True or a['grid16']>.95 or a['output']['shape']!=[c['frames']]:raise ValueError('geometry or final guard')
        else:
            for g in a['gaps']:
                o=g['options'][g['selected']]
                if not o['feasible'] or o['shape']>.25 or o['level_db']>2 or o['seam_edit_step']>.04:raise ValueError('selected infeasible')
    perf=json.loads((t.HERE/'TIMING-PERFORMANCE.json').read_text())
    if perf['source_sha256']!=r['source_sha256'] or perf['execution_authority'] is not False or perf['exact_pcm_and_metrics'] is not True:raise ValueError('performance pin')
    initial=json.loads((t.HERE/'TIMING-INITIAL.json').read_text())
    if initial['source_sha256']!=w.sha((t.HERE/'timing_initial.py').read_bytes()) or initial['cases'][6]['adaptive']['unmarked_event']['offset_from_linear_map']!=-236:raise ValueError('negative pin')
    entries={
        'nonuniform-anchors':dict(rule='Explicitly pair input and output core centers. Compare WSOLA gap helper and PV on each stationary gap; select feasible route/fade using center spectral difference, RMS and local edit derivative. Lock 961-frame cores and adjacent samples, measure final finite-grid peak.',limitations='Mono 48k generated fixtures; gaps >=12000 frames, local ratio .8–1.25. Center window proxy does not establish full-gap spectral/phase quality, tempo perception, transient detection or natural pitch preservation. Fixed uniform renderer has different timing contract.'),
        'unmarked-event':dict(rule='A visible abrupt step outside cores may be displaced. Refuse changed-length gaps with source first difference >0.35, preserve input.',limitations='Research threshold, not validated onset detector. Smooth or weak events can be missed, normal high-frequency content can trigger it. Initial pulse shifted −236 frames relative to linear map.'),
        'shared-center-profile':dict(rule='For gaps >=12000 frames, center 8192-frame observation is disjoint from <=480-frame fades. Compute source profile once per gap and output profile once per route.',limitations='Scoring kernel excludes DSP, final peak, IO. Identical center scores cannot distinguish changes outside window.',performance_sha256=w.sha((t.HERE/'TIMING-PERFORMANCE.json').read_bytes()))}
    for e in entries.values():e.update(execution_authority=False,quality='NOT_ASSESSED')
    return dict(format='audio-kg-r44-timing-experience/1',receipt_sha256=w.sha((t.HERE/'TIMING-RESULTS.json').read_bytes()),initial_receipt_sha256=w.sha((t.HERE/'TIMING-INITIAL.json').read_bytes()),entries=entries)
def query(name):
    r=json.loads((t.HERE/'TIMING-RESULTS.json').read_text());idx=json.loads((t.HERE/'TIMING-EXPERIENCE.json').read_text())
    if idx!=build(r):raise ValueError('experience mismatch')
    return dict(idx['entries'][name],measurements=json.loads((t.HERE/'TIMING-PERFORMANCE.json').read_text()) if name=='shared-center-profile' else [dict(case=c['case'],status=c['adaptive']['status'],reason=c['adaptive']['reason'],output=c['adaptive']['output'],source=c['source'],target=c['target']) for c in r['cases']])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=['nonuniform-anchors','unmarked-event','shared-center-profile']);a=p.parse_args();print(json.dumps(build(json.loads((t.HERE/'TIMING-RESULTS.json').read_text())) if a.action=='build' else query(a.name),indent=2,allow_nan=False))
