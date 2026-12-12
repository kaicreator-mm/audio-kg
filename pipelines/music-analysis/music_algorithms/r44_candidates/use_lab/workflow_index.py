"""Read-only recipe guidance bound to local synthetic-use receipts.
No dispatch, inferred source facts, production recommendation, or new global EXP ledger.
"""
import argparse
import json
from pathlib import Path
from workflows import ROOT, PARENT, sha, ROUTES, load_related
HERE=Path(__file__).resolve().parent
SPECS={
 'repair':{'candidates':['p05.inverse_softclip','p05.harmonic_am_gap','p05.matrix_pencil_gap','p05.pchip_gap','p04.biquad_peaking'],'conditions':['known tanh transfer and nonsaturated input','explicit gap coordinates and validated harmonic context','PCHIP only for <=32 frames','EQ target is separately requested'], 'guidance':'Invert the known nonlinear transfer before local gap fitting in these fixtures. Compare harmonic AM and matrix pencil; neither can reconstruct an unknown hidden event. Verify exterior PCM before EQ, then compare to an identically equalized target. Stop on model mismatch.','negative':'Wrong supplied frequency refuses; hidden high-frequency content is lost; local preservation does not survive nonneutral EQ.'},
 'vocal':{'candidates':['p01.chirp_correct','p04.relative_energy_deess','p04.sliding_peak_compressor'],'conditions':['explicit voiced spans','known source and target pitch trajectories','harmonic-fit adequacy','high-band attenuation requested'],'guidance':'Apply pitch editing to explicit voiced spans only. Compare deess-before-compress and the reverse at the same settings; the former attenuates the synthetic high-band burst slightly more. This is not a natural consonant or listening preference claim.','negative':'Unmodeled voiced noise refuses the pitch stage and stops the branch. A desired bright transient could also be attenuated.'},
 'mix':{'candidates':['p04.spectral_carve','p04.priority_peak_mix','p04.oversampled_domain_limit','p04.uniform_peak_headroom','p04.tpdf_dither'],'conditions':['explicit foreground and background roles','aligned same-clock inputs','foreground within sample ceiling','nonoverlap band relevant to target','final finite-grid check after dither'],'guidance':'Test frequency carve before peak-priority mix when preserving nonconflicting background is important. Compare local vs global limiting with identical final ceiling; global preserves more background amplitude on these fixtures but is not universally preferable. Share unchanged prefix within the comparison only.','negative':'Nonoverlap band still loses substantial amplitude, overlap projection cannot identify each stem, local/global actual peak differs, finite grid is not true-peak certification. Overbudget foreground refuses.'}
}

def build(r):
    if r['base_head']!=PARENT or r['scope']!='ACTUAL_LOCAL_GENERATED_MUSIC_FIXTURES_NOT_REAL_SONG' or r['execution_authority'] is not False or r['quality']!='NOT_ASSESSED':raise ValueError('invalid scope')
    if r['recipe_sha256']!=sha((HERE/'workflows.py').read_bytes()) or r['candidate_catalog_sha256']!=sha((ROOT/'CAPABILITIES.json').read_bytes()) or r['association_sha256']!=sha((ROOT/'ASSOCIATIONS.json').read_bytes()):raise ValueError('stale recipe or catalog')
    related=load_related()
    for row in r['calls']:
        if row['candidate'] not in ROUTES or row['source']!=related[row['candidate']]['source'] or row['catalog_entry_sha256']!=related[row['candidate']]['catalog_entry_sha256'] or row['execution_authority'] is not False:raise ValueError('stale candidate receipt')
    if len(r['calls'])!=92 or len(r['cases'])!=9 or len(set(c['case'] for c in r['cases']))!=9:raise ValueError('incomplete baseline receipt')
    entries={}
    for name,spec in SPECS.items():
        cases=[c for c in r['cases'] if c['case'].startswith(name+'-')];calls=[c for c in r['calls'] if c['case'].startswith(name+'-')]
        if len(cases)!=3 or set(c['candidate'] for c in calls)!=set(spec['candidates']):raise ValueError('recipe coverage')
        entries[name]={**spec,'case_ids':[c['case'] for c in cases],'call_indices':[c['stage'] for c in calls],'scope':'SYNTHETIC_MATCHED_FIXTURES_ONLY','quality':'NOT_ASSESSED','execution_authority':False}
    return {'format':'audio-kg-r44-use-pattern-successor/1','receipt_sha256':sha((HERE/'RESULTS.json').read_bytes()),'base_head':PARENT,'entries':entries,'execution_authority':False,'automatic_selection':False}

def load():
    r=json.loads((HERE/'RESULTS.json').read_text());s=json.loads((HERE/'PATTERNS.json').read_text())
    if s!=build(r):raise ValueError('stale pattern index; review rather than silently rebind')
    return s,r

def query(name):
    s,r=load();entry=s['entries'][name];return {**entry,'receipt_sha256':s['receipt_sha256'],'measured_cases':[c for c in r['cases'] if c['case'] in entry['case_ids']]}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['build','list','query']);p.add_argument('name',nargs='?',choices=list(SPECS));a=p.parse_args()
    if a.action=='build' and a.name is None:out=build(json.loads((HERE/'RESULTS.json').read_text()))
    elif a.action=='list' and a.name is None:out=load()[0]
    elif a.action=='query' and a.name is not None:out=query(a.name)
    else:p.error('query requires recipe name; other actions take none')
    print(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))
