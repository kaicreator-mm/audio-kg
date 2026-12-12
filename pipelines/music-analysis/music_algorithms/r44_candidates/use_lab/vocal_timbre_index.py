"""Evidence-bound advisory rules; no automatic dispatch or adoption."""
import argparse,json
import vocal_timbre as v
import workflows as w
HERE=v.HERE

def build(r):
    if (r['base_head'],r['scope'],r['execution_authority'],r['quality'])!=(v.BASE,'GENERATED_FIXTURES_ONLY',False,'NOT_ASSESSED'):raise ValueError('scope')
    for k,p in [('source_sha256',HERE/'vocal_timbre.py'),('catalog_sha256',w.ROOT/'CAPABILITIES.json'),('association_sha256',w.ROOT/'ASSOCIATIONS.json')]:
        if r[k]!=w.sha(p.read_bytes()):raise ValueError('stale '+k)
    lab=v.Lab()
    if len(r['cases'])!=6 or len(r['calls'])!=19:raise ValueError('coverage')
    for i,c in enumerate(r['calls']):
        d=lab.related[c['candidate']]
        if c['stage']!=i or c['candidate'] not in lab.func or c['source']!=d['source'] or c['catalog_entry_sha256']!=d['catalog_entry_sha256'] or c['execution_authority'] is not False:raise ValueError('call provenance')
    for i,c in enumerate(r['cases']):
        if c['case']!=f'vocal-timbre-{i}' or c['exterior_exact'] is not True or len(c['notes'])!=2:raise ValueError('case identity')
        for n in c['notes']:
            matches=[x for x in r['calls'] if x['case']==c['case'] and x['span']==n['span'] and x['candidate']==v.PITCH]
            if len(matches)!=1 or matches[0]['output']!=n['pitch']:raise ValueError('pitch link')
            if n['selected']=='compensated':
                m=[x for x in r['calls'] if x['case']==c['case'] and x['span']==n['core'] and x['candidate']==v.TIMBRE]
                if len(m)!=1 or m[0]['output']!=n['compensated_core'] or n['compensation_exterior_exact'] is not True or n['post_shape_db']>.8 or n['post_residual']>.05 or n['grid16']>.95 or any(h['shape_db'] is None or h['shape_db']>.8 or h['residual']>.05 for h in n['heldouts']):raise ValueError('compensation link or guard')
            elif n['selected'] in ('pitch-only','unchanged'):
                if n['output']!=n['pitch'] or n['selected']=='unchanged' and matches[0]['output']!=matches[0]['input']:raise ValueError('fallback output')
            else:raise ValueError('selection')
    perf=json.loads((HERE/'VOCAL-TIMBRE-PERFORMANCE.json').read_text())
    if perf['source_sha256']!=r['source_sha256'] or perf['execution_authority'] is not False:raise ValueError('performance pin')
    entries={
      'pitch-envelope':dict(rule='For supplied stationary voiced spans and an explicit excitation/filter hypothesis, compare source harmonic shape in two disjoint observed windows before applying the shifted-envelope compensation to the pitch-rendered interior. Retain pitch-only on unsupported model, cap or final guard; retain original if pitch itself refuses.',limitations='Matching synthetic magnitude-only model, supplied F0 and excitation; no blind vocal identity, true natural formant or phoneme accuracy; phase is not restored to a physical filter response; hidden/model-equivalent alternatives remain unidentifiable. Fades excluded from interior RMSE.',cases=[c['case'] for c in r['cases']]),
      'support':dict(rule='Crop the settled interior after pitch fade; apply envelope compensation there with another bounded fade, then check actual exterior PCM at both stages and report edit derivative separately.',limitations='Exact exterior does not imply unchanged interior phase, seamless perception or arbitrary downstream protection.'),
      'shared-profile':dict(rule='When observed windows have the same length and F0 basis, share the matrix factorization with independent right-hand sides, not a joint shared coefficient fit.',limitations='Kernel measurement only; no end-to-end or all-hardware guarantee.',performance_sha256=w.sha((HERE/'VOCAL-TIMBRE-PERFORMANCE.json').read_bytes()))}
    for e in entries.values():e.update(execution_authority=False,quality='NOT_ASSESSED')
    return dict(format='audio-kg-r44-vocal-timbre-experience/1',receipt_sha256=w.sha((HERE/'VOCAL-TIMBRE-RESULTS.json').read_bytes()),entries=entries)

def query(name):
    r=json.loads((HERE/'VOCAL-TIMBRE-RESULTS.json').read_text());idx=json.loads((HERE/'VOCAL-TIMBRE-EXPERIENCE.json').read_text())
    if idx!=build(r):raise ValueError('experience mismatch')
    return dict(idx['entries'][name],measurements=json.loads((HERE/'VOCAL-TIMBRE-PERFORMANCE.json').read_text()) if name=='shared-profile' else r['cases'])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=['pitch-envelope','support','shared-profile']);a=p.parse_args();print(json.dumps(build(json.loads((HERE/'VOCAL-TIMBRE-RESULTS.json').read_text())) if a.action=='build' else query(a.name),indent=2,allow_nan=False))
