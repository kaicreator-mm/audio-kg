"""Evidence-bound advisory lookup; does not select or execute on user audio."""
import argparse,json
from pathlib import Path
import selection as s
import workflows as w
HERE=Path(__file__).resolve().parent
RULES={
 'repair':{'conditions':['known damaged span','two disjoint observed validation windows','matching local model'],'rule':'Rank complete routes by worst held-out relative RMSE with exact exterior protection. Render in order until an actual feasible output. Abstain if none.','limitation':'Local context is not evidence of unknown gap content. Tiny differences between matched models are numerical, not a general ranking.'},
 'vocal':{'conditions':['explicit permitted support and transition','explicit high-band attenuation target','final PCM protection'],'rule':'Compare original orders and local convex blends. Measure final protected samples and non-target level, not only first-stage protection.','limitation':'Support and frequency are supplied, not detected. Convex blend does not prove natural timing, phase or listening quality; its edge has zero edit gain, not a general seam certificate.'},
 'mix':{'conditions':['aligned supplied foreground/background','explicit retention floor','final finite-grid ceiling'],'rule':'Select only complete routes meeting both constraints; otherwise no selected artifact. Measure after quantization.','limitation':'Finite-grid peak is not certified true peak; absolute nonoverlap loss remains substantial; no loudness-matched aesthetic ranking.'}
}
def build(r):
    if r['scope']!='GENERATED_FIXTURES_ONLY' or r['execution_authority'] is not False or r['quality']!='NOT_ASSESSED' or r['base_head']!=s.BASE:raise ValueError('scope')
    for k,p in [('recipe_sha256',HERE/'selection.py'),('prior_receipt_sha256',HERE/'RESULTS.json'),('catalog_sha256',w.ROOT/'CAPABILITIES.json'),('association_sha256',w.ROOT/'ASSOCIATIONS.json')]:
        if r[k]!=w.sha(p.read_bytes()):raise ValueError('stale '+k)
    if len(r['cases'])!=13 or len(r['calls'])!=93 or len(set(c['case'] for c in r['cases']))!=13:raise ValueError('incomplete receipt')
    lab=w.Lab()
    for i,c in enumerate(r['calls']):
        d=lab.related[c['candidate']]
        if c['stage']!=i or c['source']!=d['source'] or c['catalog_entry_sha256']!=d['catalog_entry_sha256'] or c['execution_authority'] is not False:raise ValueError('stale call')
    for c in r['cases']:
        d=c['decision'];expected=s.choose(c.get('rendered_routes',c['routes']),d['constraints'],d['objective'])
        if d!=expected:raise ValueError('decision mismatch')
    entries={}
    for k,rule in RULES.items():
        cases=[c for c in r['cases'] if c['case'].startswith(k+'-')];indices=[x['stage'] for x in r['calls'] if x['case'] in {c['case'] for c in cases}]
        entries[k]={**rule,'cases':[c['case'] for c in cases],'call_indices':indices,'selected':sum(c['decision']['selected'] is not None for c in cases),'no_feasible':sum(c['decision']['selected'] is None for c in cases),'quality':'NOT_ASSESSED','execution_authority':False}
    return {'format':'audio-kg-r44-use-selection-experience/1','receipt_sha256':w.sha((HERE/'SELECTION-RESULTS.json').read_bytes()),'entries':entries,'execution_authority':False}
def load():
    r=json.loads((HERE/'SELECTION-RESULTS.json').read_text());idx=json.loads((HERE/'SELECTION-EXPERIENCE.json').read_text())
    if build(r)!=idx:raise ValueError('stale experience')
    return idx,r
def query(name):
    idx,r=load();e=idx['entries'][name];return {**e,'receipt_sha256':idx['receipt_sha256'],'measurements':[c for c in r['cases'] if c['case'] in e['cases']]}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=list(RULES));a=p.parse_args()
    if a.action=='build' and a.name is None:r=build(json.loads((HERE/'SELECTION-RESULTS.json').read_text()))
    elif a.action=='query' and a.name:r=query(a.name)
    else:p.error('query requires name')
    print(json.dumps(r,indent=2,allow_nan=False))
