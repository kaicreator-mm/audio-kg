"""Read-only evidence handoff, never changes registry, native issues or activation."""
import hashlib,json,re,sys,subprocess
from pathlib import Path
from collections import Counter,defaultdict
if len(sys.argv)!=3: raise SystemExit('usage: python build_closeout.py REPO_ROOT EVIDENCE_DIR')
base=Path(sys.argv[1]).resolve()
root=Path('pipelines/music-analysis/music_algorithms/r44_candidates')
local=base/root
out=Path(sys.argv[2]).resolve()
head='2edaee820caabe0cf5257f16d7880291242b602b'
tree='24e6bfe5be5ab6a40bb3919d44618cacd53961dc'
sys.path.insert(0,str(local))
from candidate_catalog import load_catalog,load_related
c=load_catalog(); a=load_related(); items={x['id']:x for x in c['candidates']}
assert len(items)==len(a)==248 and set(items)==set(a)
# Exact frozen design's 22 required units and route targets, transcribed from
# CANDIDATE-POOL.json blob 28f2abd12d1cb6be28a526a94a42317beabc3e01.
# Pairs are deliberately different mechanisms at original fixture scope only.
plans=[
('vocal.pitch.shift',2,['p01.spectral_pitch_shift','p01.periodic_granular_pitch'],'spectral phase-vocoder/resampling versus explicit stationary-period granular overlap'),
('vocal.pitch.correct',2,['p01.context_note_correction','p01.explicit_contour_correct'],'context Viterbi target + per-span spectral render versus explicit Hilbert IF target correction; input contracts differ'),
('vocal.pitch.expression',2,['p01.hilbert_expression','p01.harmonic_expression'],'analytic single-component phase modulation versus explicit harmonic model resynthesis; different domains'),
('vocal.formant.control',2,['p02.cepstral_envelope','p02.lpc_formant_warp'],'cepstral envelope warp versus LPC envelope warp; no independently known natural formants'),
('vocal.timbre.restore',2,['p02.reference_harmonic_timbre','p02.reference_lpc_transfer'],'reference harmonic gains versus all-pole envelope transfer; supplied reference validity required'),
('vocal.timing.edit',2,['p03.phase_vocoder','p03.ffmpeg_tempo'],'phase vocoder versus FFmpeg atempo time-domain implementation; no anchor guarantee'),
('vocal.timing.transient',1,['p03.anchored_wsola'],'explicit protected core/anchor WSOLA; not transient inference'),
('vocal.eq.parametric',2,['p04.linear_phase_fir_eq','p04.biquad_peaking'],'linear-phase FIR versus causal IIR peaking'),
('vocal.eq.dynamic',2,['p04.spectral_dynamic_eq','p04.causal_dynamic_eq'],'centered spectral WOLA versus causal band-selective dynamic processing'),
('vocal.dynamics.compress',2,['p04.sliding_peak_compressor','p04.multiband_rms'],'sliding peak wideband versus RMS multiband'),
('vocal.dynamics.deess',2,['p04.relative_energy_deess','p04.ffmpeg_deess'],'relative-band energy detector versus external FFmpeg deesser; no phonetic discrimination proof'),
('audio.limit.truepeak',1,['p04.oversampled_domain_limit'],'oversampled domain limiter; finite-grid evidence only, not certified true peak'),
('vocal.deplosive',1,['p04.explicit_span_deplosive'],'explicit span suppression; labels must be provided'),
('vocal.breath.control',1,['p04.explicit_breath_target'],'explicit breath event gain; no semantic breath detection'),
('audio.defect.detect',1,['p05.compound_defect_evidence'],'read-only proposals, not validated defect classifier'),
('audio.denoise',2,['p05.reference_wiener','p05.haar_reference_shrink'],'reference spectral Wiener versus Haar shrinkage; reference contamination hazard'),
('audio.declip',1,['p05.projected_declip'],'bounded bandlimited projection with known clipping ceiling'),
('audio.declick',1,['p05.bidirectional_ar_declick'],'explicit gap AR repair; no automatic click classification'),
('audio.spectral.repair',2,['p05.local_spectral_inpaint','p05.ar_spectral_inpaint'],'local spectral interpolation versus AR spectral inpaint; explicit mask and different assumptions'),
('vocal.dereverb',2,[],'historical explicit sparse reflection inverse; second route and unknown-room applicability not reconciled'),
('vocal.bleed.remove',2,[],'historical reference cancellation; independent adaptive route not reconciled'),
('vocal.stem.restore',2,[],'historical specialized residual suppression after fixed-mask separation; no second route or real separation baseline qualified')]
assert len(plans)==22 and sum(n==2 for _,n,_,_ in plans)==15
# Bind every individual representative test to its folder and command, not just batch counts.
seen={}; batches=[]
for b in range(1,7):
    p=out/f'SMOKE-{b}.txt'; txt=p.read_text(); assert (out/f'SMOKE-{b}.exit').read_text().strip()=='0'
    folder=None; count=0
    for line in txt.splitlines():
        m=re.fullmatch(r'=== (\S+) : (\d+) representative routes ===',line)
        if m: folder=m[1];continue
        m=re.fullmatch(r'(\w+) \(([^)]+)\) \.\.\. ok',line)
        if m:
            key=(folder,m[2]);assert key not in seen;seen[key]=b;count+=1
    assert count==int(re.search(r'(\d+) representative routes completed',txt)[1])
    batches.append({'batch':b,'passed':count,'exit':0,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
expect={(r['test']['cwd'],r['test']['command'][-1]) for r in a.values()}
assert len(expect)==248 and set(seen)==expect
rows=[]
for unit,target,chosen,note in plans:
    raw=sorted(x['id'] for x in items.values() if x['unit']==unit)
    assert set(chosen)<=set(raw)
    rows.append({'unit':unit,'target_distinct_routes':target,'raw_candidates':len(raw),'candidate_ids':raw,'representative_route_shortlist':[{'id':i,'source':a[i]['source'],'test':a[i]['test']['command'][-1],'cwd':a[i]['test']['cwd'],'fresh_smoke_batch':seen[(a[i]['test']['cwd'],a[i]['test']['command'][-1])],'limitations':a[i]['limitations']} for i in chosen],'mechanism_or_gap':note,'research_disposition':'REPRESENTATIVE_PASS_ORIGINAL_SCOPE' if chosen else 'HOLD_HISTORICAL_LOCATOR_ONLY','shared_natural_scope_and_formal_gate':'NOT_ASSESSED','engineering_gate':'PENDING_INDEPENDENT_EXACT_SCOPE_RECONCILIATION' if chosen else 'HOLD'})
assert sum(bool(r['raw_candidates']) for r in rows)==19 and sum(r['target_distinct_routes']==2 and r['raw_candidates']>=2 for r in rows)==12
# Verify latest historical delivery manifest against files; earlier manifests pin
# their own historical revisions, not the latest versions of mutable indices.
latest=base/'docs/architecture/v020/v02/r4.4/FOCUSED01-USE-PASS10-SHA256SUMS'
for line in latest.read_text().splitlines():
    digest,name=line.split('  ',1);assert hashlib.sha256((base/name).read_bytes()).hexdigest()==digest
# Pin all tracked candidate-directory files; exclude interpreter caches and
# two exact local-only paths identified by the initial remote tree comparison.
# The original comparison failure is retained in SOURCE-COMPARE-INITIAL.json.
local_only={
    root/'p01_p05_library/BENCHMARK-ERROR.txt',
    root/'use_lab/CHAIN-EX-QUERY.json',
}

pins=[]
for p in sorted(local.rglob('*')):
    if not p.is_file() or '__pycache__' in p.parts:continue
    if p.relative_to(base) in local_only: continue
    assert not p.is_symlink();raw=p.read_bytes()
    pins.append({'path':p.relative_to(base).as_posix(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'sha256':hashlib.sha256(raw).hexdigest()})
assert len(pins)==599
# Specific frozen design contract verified remotely in read-only source tree.
use_manifests=[]
for i in range(1,11):
    p=base/f'docs/architecture/v020/v02/r4.4/FOCUSED01-USE-PASS{i}-SHA256SUMS';b=p.read_bytes();use_manifests.append({'path':p.relative_to(base).as_posix(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),'sha256':hashlib.sha256(b).hexdigest()})
result={'format':'audio-kg-r44-focused01-closeout/1','status':'IMPLEMENTER_RESEARCH_HANDOFF_READY_FOR_INDEPENDENT_REVIEW_NOT_FORMAL_CLOSE','source':{'head':head,'tree':tree,'pr':480,'design_pr':479,'design_head':'5e1851d3a5d43b3c81dbd7e8a905f131fcb5db69','plan_blob':'28f2abd12d1cb6be28a526a94a42317beabc3e01'},'counts':{'baseline':168,'added':80,'candidates':248,'associations':248,'fresh_representative_tests':248,'unique_test_commands':248,'folders':37,'use_passes':10,'generated_primary_scenarios':75,'required_units':22,'raw_covered_units':19,'dual_targets':15,'raw_dual_covered':12,'selected_shortlist_routes':31},'fresh_smoke':batches,'runtime':{'python':sys.version.split()[0],'numpy':__import__('numpy').__version__,'scipy':__import__('scipy').__version__,'gpu':0},'unit_reconciliation':rows,'historical_p06_locator':'p01_p05_focused/P06-INHERITANCE.json','latest_regression':{'head':head,'receipt':'https://github.com/kaicreator-mm/audio-kg/issues/402#issuecomment-7660462391','use':151,'catalog':15,'experience':44,'total':210,'reexecuted_this_closeout':False},'use_pass_manifests':use_manifests,'source_fingerprints':pins,'local_only_exclusions':sorted(p.as_posix() for p in local_only),'limits':['Representative fixture scope only; 12 mechanism pairs are reviewer shortlists, not proven distinct alternatives on a common natural-use contract. Some units require semantic inference, independent references or certified metering not established by these tests.','P06 existing locators inherited read-only, all six route slots remain unreconciled for R44. No new P06 experiment or replay.','No full historical suite rerun this closeout. No real-song/DEV execution, formal ACU qualification, natural quality, independent acceptance, native graph changes or execution authority.','R4.4 NOT_ACTIVE; PR479/480 unmerged as of review; preserve supported serialized transition and all previous gate/claim constraints. This handoff does not close Z01 or mark native tasks completed.','No R4.5 definition or activation in this handoff. Stop additional count-driven expansion; successor may inherit exact assets only subject to existing authority and gates.']}
assert sum(len(r['representative_route_shortlist']) for r in rows)==31
(out/'RESEARCH-HANDOFF.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'candidates':len(a),'smoke':sum(b['passed'] for b in batches),'shortlist':31,'source_pins':len(pins),'historical_use_manifests':len(use_manifests),'required':19,'raw_dual':12}))
