"""Evidence-bound read-only quality experience lookup, not execution authority."""
import argparse,json
from pathlib import Path
import quality as q
import workflows as w
import selection as s
HERE=Path(__file__).resolve().parent
RULES={
 'budget':{'rule':'Keep foreground gain floor and overlap floor explicit; solve band gains under finite-grid peak budget. Compare strict and bounded foreground contracts separately; measure again after quantization.', 'limitation':'Fixed lead preserved as an additive term, not isolated from the summed mix. Strict foreground produced less background retention than prior unconstrained mix; .95 gain floor is a different contract. Hard FFT bands can ring and require periodic/boundary context; not source separation or certified true peak.'},
 'near-gap':{'rule':'Add disjoint nearer observed holdouts to distant validation if local model continuity is required; no eligible route means unchanged audio.', 'limitation':'Local rejection is conservative, may reject an otherwise recoverable gap. Identical observed PCM cannot reveal hidden events; near holdouts do not certify gap truth.'},
 'fade':{'rule':'Compare explicit allowed transition widths with final attenuation, edit derivative, exterior equality and peak constraints; minimize non-target waveform error rather than level alone.', 'limitation':'Generated single-burst fixtures, supplied support; derivative of edit is not perceptual seam quality. Shorter fades are not always better.'}}
def build(r):
    if r['base_head']!=q.BASE or r['scope']!='GENERATED_FIXTURES_ONLY' or r['execution_authority'] is not False or r['quality']!='NOT_ASSESSED':raise ValueError('scope')
    for k,p in [('source_sha256',HERE/'quality.py'),('prior_sha256',HERE/'SELECTION-RESULTS.json'),('catalog_sha256',w.ROOT/'CAPABILITIES.json'),('association_sha256',w.ROOT/'ASSOCIATIONS.json')]:
        if r[k]!=w.sha(p.read_bytes()):raise ValueError('stale '+k)
    if len(r['cases'])!=12 or len(r['calls'])!=60 or len({c['case'] for c in r['cases']})!=12:raise ValueError('incomplete receipt')
    lab=w.Lab()
    for i,c in enumerate(r['calls']):
        d=lab.related[c['candidate']]
        if c['stage']!=i or c['source']!=d['source'] or c['catalog_entry_sha256']!=d['catalog_entry_sha256'] or c['execution_authority'] is not False:raise ValueError('stale call')
    for c in r['cases']:
        if c['case'].startswith('fade'):
            d=c['decision'];assert d==s.choose(c['rows'],d['constraints'],d['objective'])
        if c['case'].startswith('budget'):
            for k,v in c['variants'].items():
                if v['selected'] is not None:
                    b=v['budget'];g=b['gains'];assert b['status']=='RENDERED' and b['lead_floor']<=g[0]<=1 and .05<=g[1]<=.5 and c['retention_floor']<=g[2]<=1 and v['selected']['grid16']<=.4 and v['selected']['retention']>=c['retention_floor']
        if c['case'].startswith('near-gap'):
            for v in c['rows']:
                for group in ('near','far'):
                    assert v[group+'_eligible']==all(v['errors'][f'{group}-{i}'] is not None and v['errors'][f'{group}-{i}']<=.08 for i in range(2))
            eligible=[v for v in c['rows'] if v['near_eligible'] and v['actual'] is not None];expected=min(eligible,key=lambda v:(max(v['errors']['far-0'],v['errors']['far-1']),v['route']))['route'] if eligible else None;assert c['selected']==expected
    entries={}
    for k,rule in RULES.items():
        cases=[c['case'] for c in r['cases'] if c['case'].startswith(k+'-')];entries[k]={**rule,'cases':cases,'call_indices':[c['stage'] for c in r['calls'] if c['case'] in cases],'quality':'NOT_ASSESSED','execution_authority':False}
    return dict(format='audio-kg-r44-use-quality-experience/1',receipt_sha256=w.sha((HERE/'QUALITY-RESULTS.json').read_bytes()),entries=entries,execution_authority=False)
def query(name):
    r=json.loads((HERE/'QUALITY-RESULTS.json').read_text());idx=json.loads((HERE/'QUALITY-EXPERIENCE.json').read_text());assert build(r)==idx;e=idx['entries'][name];return {**e,'receipt_sha256':idx['receipt_sha256'],'measurements':[c for c in r['cases'] if c['case'] in e['cases']]}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=list(RULES));a=p.parse_args();r=build(json.loads((HERE/'QUALITY-RESULTS.json').read_text())) if a.action=='build' else query(a.name);print(json.dumps(r,indent=2,allow_nan=False))
