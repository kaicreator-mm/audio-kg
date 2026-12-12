"""Read-only evidence-bound temporal mixing guidance."""
import argparse,json
import numpy as np
import temporal_budget as t
import workflows as w
HERE=t.HERE

def build(r):
    if (r['base_head'],r['scope'],r['quality'],r['execution_authority'])!=(t.BASE,'GENERATED_FIXTURES_ONLY','NOT_ASSESSED',False):raise ValueError('scope')
    for key,p in [('source_sha256',HERE/'temporal_budget.py'),('prior_sha256',HERE/'QUALITY-RESULTS.json'),('catalog_sha256',w.ROOT/'CAPABILITIES.json'),('association_sha256',w.ROOT/'ASSOCIATIONS.json')]:
        if r[key]!=w.sha(p.read_bytes()):raise ValueError('stale '+key)
    assert [c['case'] for c in r['cases']]==[f'temporal-{i}' for i in range(6)] and len(r['calls'])==8
    lab=w.Lab()
    for i,c in enumerate(r['calls']):
        d=lab.related[c['candidate']];assert c['candidate']=='p04.tpdf_dither' and c['stage']==i and c['source']==d['source'] and c['catalog_entry_sha256']==d['catalog_entry_sha256'] and c['execution_authority'] is False
    for c in r['cases']:
        a,b=[c['variants'][k]['measured'] for k in ('constant','temporal')];assert c['selected']==t.choose(a,b) and c['strict_modulation_selected']==t.choose(a,b,.01)
        for key,v in c['variants'].items():
            m=v['measured'];d=v['budget']
            if m is not None:
                assert d['status']=='RENDERED' and m['grid16']<=.4 and .95<=m['lead_gain']<=1 and 0<=m['residual_gain_min']<=m['residual_gain_max']<=1+1e-8
                matches=[x for x in r['calls'] if x['case']==c['case'] and x['branch']==key+'-master'];assert len(matches)==1 and matches[0]['output']==m['output'] and matches[0]['input']==d['output']
                if key=='temporal':
                    for g in [d['overlap_knots'],d['residual_knots']]:assert max(abs(np.diff(g)))<=d['max_step']+1e-8
        assert c['output']==(None if c['selected'] is None else c['variants'][c['selected']]['measured']['output'])
    return {'format':'audio-kg-r44-temporal-experience/1','receipt_sha256':w.sha((HERE/'TEMPORAL-RESULTS.json').read_bytes()),'entries':{'temporal-budget':{'rule':'On supplied stems with nonstationary foreground, compare constant gain to slope-bounded time-varying band gains under same peak/foreground contract; verify after dither; retain constant route if no meaningful carrier benefit or modulation exceeds caller budget.','limitations':'Generated periodic carrier backgrounds; time variation introduces modulation sidebands; lower minimum gain may increase pumping. RMS/loudness differ, not perceptual ranking. Finite sampled-grid peaks only, no natural-audio or true-peak certification.','cases':[c['case'] for c in r['cases']],'execution_authority':False,'quality':'NOT_ASSESSED'},'shared-preparation':{'rule':'For two envelope slope requests, reuse identical weighted-sample interpolation basis and solve independently; never multiply interpolated waveforms by interpolated envelopes as an equivalent operator.','limitations':'Request-local reuse only; cost depends on knot count and duration; exact recipe and numerical runtime required.','performance_sha256':w.sha((HERE/'TEMPORAL-PERFORMANCE.json').read_bytes()),'execution_authority':False,'quality':'NOT_ASSESSED'}}}

def query(name):
    r=json.loads((HERE/'TEMPORAL-RESULTS.json').read_text());idx=json.loads((HERE/'TEMPORAL-EXPERIENCE.json').read_text());assert build(r)==idx
    e=idx['entries'][name];return dict(e,measurements=r['cases'] if name=='temporal-budget' else json.loads((HERE/'TEMPORAL-PERFORMANCE.json').read_text()))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=['temporal-budget','shared-preparation']);a=p.parse_args();r=build(json.loads((HERE/'TEMPORAL-RESULTS.json').read_text())) if a.action=='build' else query(a.name);print(json.dumps(r,indent=2,allow_nan=False))
