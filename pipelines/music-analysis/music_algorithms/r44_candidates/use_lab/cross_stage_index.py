"""Evidence-bound cross-stage advisory experience; never execution authority."""
import argparse,json
import cross_stage as c
import workflows as w
HERE=c.HERE

def read(name):return json.loads((HERE/name).read_text())
def build():
    r=read('CROSS-STAGE-RESULTS.json');p=read('CROSS-STAGE-PERFORMANCE.json');initial=read('CROSS-STAGE-INITIAL.json')
    if (r['base_head'],r['scope'],r['execution_authority'],r['quality'])!=(c.BASE,'GENERATED_FIXTURES_ONLY',False,'NOT_ASSESSED'):raise ValueError('scope')
    for k,path in [('source_sha256',HERE/'cross_stage.py'),('catalog_sha256',w.ROOT/'CAPABILITIES.json'),('association_sha256',w.ROOT/'ASSOCIATIONS.json')]:
        if r[k]!=w.sha(path.read_bytes()):raise ValueError('stale '+k)
    if any(w.sha((HERE/n).read_bytes())!=h for n,h in r['upstream'].items()):raise ValueError('upstream drift')
    if p['source_sha256']!=r['source_sha256'] or p['exact_pcm_and_receipts'] is not True or p['execution_authority'] is not False:raise ValueError('performance pin')
    if initial['source_sha256']!=w.sha((HERE/'cross_stage_initial.py').read_bytes()) or initial['cases'][7]['final']['reason']!='FINAL_GUARD':raise ValueError('initial pin')
    if len(r['cases'])!=8 or len(r['timing_calls'])!=30 or len(r['vocal_calls'])!=14:raise ValueError('coverage')
    related=w.load_related()
    for call in r['timing_calls']+r['vocal_calls']+r['wrong_observation_control']['calls']:
        row=related[call['candidate']]
        if call['source']!=row['source'] or call['catalog_entry_sha256']!=row['catalog_entry_sha256'] or call['execution_authority'] is not False:raise ValueError('call source')
    for i,row in enumerate(r['cases']):
        f=row['final'];s=row['stage']
        if row['case']!=f'cross-stage-{i}' or f['output']!=row['output'] or s['output']!=row['timed'] or s['input']!=row['input']:raise ValueError('stage chain')
        if i<4:
            if f['status']!='RENDERED' or f['final_selected'] is not True or not f['cores_exact'] or not f['exterior_exact'] or f['grid16']>.95:raise ValueError('protection')
            for n in f['notes']:
                plan=n['plan']
                if plan['clock']!=row['timed'] or plan['span']!=n['span'] or not c.safe_span(*n['span'],s['gaps']):raise ValueError('coordinate')
                if plan['origin']=='exact-translation' and c.translate(s['gaps'],*plan['source_span'])!=tuple(n['span']):raise ValueError('translation')
        else:
            if f['final_selected'] is not False or not row['timed_exact'] or f['notes'] or any(q['case']==row['case'] for q in r['vocal_calls']):raise ValueError('refusal')
    if r['cases'][7]['final']['requested_final_cap_satisfied'] is not False or r['cases'][7]['final']['reason']!='IMMUTABLE_CORE_PEAK':raise ValueError('infeasible ceiling')
    bad=r['wrong_observation_control']
    if bad['wrong_outside_intended_changed']<=0 or bad['correct_outside_intended_changed']!=0:raise ValueError('negative control')
    entries={
        'output-clock':dict(rule='Bind every downstream span to the exact timing output fingerprint. Translate source spans only in equal-length copied gaps; changed gaps require fresh explicit output-clock observations. Keep timing seams and core neighbors outside editable spans.',limitations='Generated caller observations, not automatic alignment; a wrong observation honestly or falsely labelled current can still pass geometry. Fingerprint is artifact identity, not authority or semantic proof.',evidence='eight cases plus deliberately wrong-observation control'),
        'atomic-protection':dict(rule='If timing refuses, do not run local vocal processing. Validate all spans before rendering; an immutable sample above the final ceiling proves infeasibility. Return timing-only diagnostic on downstream refusal, not a selected final artifact.',limitations='Timing-only rollback may itself exceed the requested final cap; explicit receipt says so. Finite 16x grid is not true-peak certification. No whole-song or natural listening claim.'),
        'shared-timing-prefix':dict(rule='For distinct downstream timbre policies with exactly the same timing source, anchors, lengths and settings, reuse the immutable timing artifact. Keep downstream note receipts and separate policy decisions.',limitations='Two generated alternatives, not universal speedup; no cache across unrelated input, policy or runtime.',performance_sha256=w.sha((HERE/'CROSS-STAGE-PERFORMANCE.json').read_bytes()))}
    for e in entries.values():e.update(execution_authority=False,quality='NOT_ASSESSED')
    return dict(format='audio-kg-r44-cross-stage-experience/1',receipt_sha256=w.sha((HERE/'CROSS-STAGE-RESULTS.json').read_bytes()),initial_sha256=w.sha((HERE/'CROSS-STAGE-INITIAL.json').read_bytes()),entries=entries)
def query(name):
    idx=read('CROSS-STAGE-EXPERIENCE.json')
    if idx!=build():raise ValueError('experience drift')
    r=read('CROSS-STAGE-RESULTS.json');return dict(idx['entries'][name],measurements=read('CROSS-STAGE-PERFORMANCE.json') if name=='shared-timing-prefix' else dict(cases=[dict(case=x['case'],final=x['final'],timed_exact=x['timed_exact']) for x in r['cases']],negative=r['wrong_observation_control']))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=['output-clock','atomic-protection','shared-timing-prefix']);a=p.parse_args();print(json.dumps(build() if a.action=='build' else query(a.name),indent=2,allow_nan=False))
