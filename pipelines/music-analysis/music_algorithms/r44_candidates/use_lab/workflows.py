"""Fixed, source-free cross-folder use recipes, not an ACU dispatcher.

Only built-in deterministic fixtures; no audio paths, arbitrary plugins, real-source
permission, automatic quality promotion, or modification of existing evidence.
"""
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
from time import perf_counter
from dataclasses import asdict, is_dataclass
import numpy as np
import scipy
from scipy import signal
ROOT=Path(__file__).resolve().parents[1]
for folder in ('p01_p05_focused','p04_p05_focused','p01_p05_library','p01_p05_mature','p04_relative_deess','p04_peak_compressor','p04_production','p04_p01_mixcraft','p01_p05_composition'):
    sys.path.insert(0,str(ROOT/folder))
sys.path.insert(0,str(ROOT))
from candidate_catalog import load_related
import focused, adaptive_repair, library, mature, relative_deess, r44_peak_compressor, production, mixcraft, composition

RATE=48000
N=48000
PARENT='d2afcfad3b3df34c0ca7cf08fde71778d836cb07'
# Explicit fixed entrypoint table, never interpret metadata as executable code.
ROUTES={
 'p05.inverse_softclip':adaptive_repair.inverse_softclip,
 'p05.harmonic_am_gap':adaptive_repair.harmonic_am_gap,
 'p05.matrix_pencil_gap':focused.matrix_pencil_gap,
 'p05.pchip_gap':library.pchip_gap,
 'p04.biquad_peaking':mature.biquad_peaking,
 'p01.chirp_correct':focused.chirp_correct,
 'p04.relative_energy_deess':relative_deess.render,
 'p04.sliding_peak_compressor':r44_peak_compressor.compress,
 'p04.spectral_carve':mixcraft.spectral_carve,
 'p04.priority_peak_mix':mixcraft.priority_peak_mix,
 'p04.oversampled_domain_limit':production.oversampled_domain_limit,
 'p04.uniform_peak_headroom':composition.uniform_peak_cap,
 'p04.tpdf_dither':production.tpdf_dither,
}

def sha(data):return hashlib.sha256(data).hexdigest()
def fp(x):
    a=np.ascontiguousarray(x);return {'sha256':sha(a.tobytes()),'shape':list(a.shape),'dtype':a.dtype.str}
def jsonify(v):
    if isinstance(v,np.ndarray):return fp(v)
    if is_dataclass(v):return jsonify(asdict(v))
    if isinstance(v,np.generic):return jsonify(v.item())
    if isinstance(v,dict):return {str(k):jsonify(w) for k,w in v.items()}
    if isinstance(v,(tuple,list)):return [jsonify(w) for w in v]
    if v is None or type(v) in (int,float,str,bool):return v
    raise ValueError('unsupported receipt value')
def rms(x):return float(np.sqrt(np.mean(np.asarray(x,dtype=float)**2)))
def err(x,y):return rms(x.astype(float)-y)
def peak(x):return float(np.max(abs(x)))
def grid(x):return peak(signal.resample_poly(x.astype(float),16,1,axis=0,window=('kaiser',12.)))
def amp(x,f):
    n=len(x);t=np.arange(n)/RATE;return float(2*abs(np.dot(x.astype(float),np.exp(-2j*np.pi*f*t)))/n)
def tone(f,a=.1,n=N):return a*np.sin(2*np.pi*f*np.arange(n)/RATE)

def validate_pcm(x):
    if type(x) is not np.ndarray or x.dtype!=np.dtype('float32') or x.shape!=(N,) or not np.isfinite(x).all() or peak(x)>1:raise ValueError('fixed mono synthetic fixture geometry')

class Lab:
    def __init__(self):
        self.related=load_related();self.rows=[];self.elapsed=[]
        for name,func in ROUTES.items():
            row=self.related[name];p=Path(sys.modules[func.__module__].__file__).resolve()
            if p!=(ROOT/row['source']['path']).resolve() or sha(p.read_bytes())!=row['source']['sha256']:
                raise ValueError('loaded module identity mismatch')
    def call(self,case,branch,ident,x,*args,**kwargs):
        validate_pcm(x);before=fp(x);params=jsonify({'args':args,'kwargs':kwargs});start=perf_counter()
        r=ROUTES[ident](x,*args,**kwargs);elapsed=perf_counter()-start
        if isinstance(r,tuple):y,detail=r;state=detail['state'];reason=detail.get('reason','')
        else:y=r.audio;state=r.status;reason=r.reason;detail=getattr(r,'detail',{})
        validate_pcm(y)
        if fp(x)!=before or params!=jsonify({'args':args,'kwargs':kwargs}):raise ValueError('mutated stage input or reference')
        success=state in ('RENDERED','IDENTITY','BYPASS','IDENTITY_RATIO','IDENTITY_BELOW_THRESHOLD')
        if not success and not np.array_equal(x,y):raise ValueError('refusal must preserve exact stage input')
        if state!='RENDERED' and success and not np.array_equal(x,y):raise ValueError('identity modified input')
        self.rows.append(dict(case=case,branch=branch,stage=len(self.rows),candidate=ident,source=self.related[ident]['source'],catalog_entry_sha256=self.related[ident]['catalog_entry_sha256'],input=before,parameters=params,output=fp(y),state=state,reason=reason,detail=jsonify(detail),peak=peak(y),scope='SYNTHETIC_ONLY',execution_authority=False))
        self.elapsed.append(elapsed)
        return y,success
    def chain(self,case,branch,x,steps):
        for ident,args,kwargs in steps:
            x,ok=self.call(case,branch,ident,x,*args,**kwargs)
            if not ok:return x,False
        return x,True

def step(id,*args,**kwargs):return (id,args,kwargs)

def repair_case(lab,i):
    f=[220,300,440][i];a,b=7800,7800+[24,64,128][i]
    t=np.arange(N)/RATE
    # Two notes and an independently generated high-band event, gap inside note 1.
    x=(.25*np.sin(2*np.pi*f*t)+.07*np.cos(4*np.pi*f*t)).astype('f4')
    x[24000:]=(.17*tone(f*1.25,1,n=N-24000)+.04*tone(f*2.5,1,n=N-24000)).astype('f4')
    x[19500:20500]+=(.025*np.random.default_rng(40+i).normal(size=1000)).astype('f4')
    damaged=(.8*np.tanh(2*x.astype(float))).astype('f4');damaged[a:b]=0
    inv=step('p05.inverse_softclip');am=step('p05.harmonic_am_gap',a,b,f,2,512);mp=step('p05.matrix_pencil_gap',a,b,256,4);pchip=step('p05.pchip_gap',a,b);eq=step('p04.biquad_peaking',1100.,1.,-3.)
    case=f'repair-{i}';target,ok=lab.chain(case,'matched-clean-eq',x,[eq]);assert ok
    base,ok=lab.chain(case,'inverse-only',damaged,[inv]);assert ok
    results={}
    for label,route in [("inverse-am",am),("inverse-pencil",mp)]+([("inverse-pchip",pchip)] if b-a<=32 else []):
        repaired,ok=lab.chain(case,label,base,[route]);assert ok
        assert np.array_equal(repaired[:a],base[:a]) and np.array_equal(repaired[b:],base[b:])
        final,ok=lab.chain(case,label+'-eq',repaired,[eq]);assert ok
        results[label]={'gap_rmse':err(repaired[a:b],x[a:b]),'whole_rmse':err(repaired,x),'final_matched_rmse':err(final,target),'intermediate_exterior_exact':True,'final_exterior_vs_original_rmse':err(final[b:],x[b:])}
    reversed_audio,ok=lab.chain(case,'gap-before-inverse',damaged,[am,inv]);results['gap-before-inverse']={'completed':ok,'whole_rmse':err(reversed_audio,x)}
    # Unknown hidden event cannot be inferred from identical observed samples.
    hidden=x.copy();hidden[a:b]+=(.07*np.sin(2*np.pi*7300*np.arange(b-a)/RATE)).astype('f4')
    y,ok=lab.chain(case,'hidden-event-control',base,[am]);assert ok
    wrong,wrong_ok=lab.chain(case,'wrong-frequency-control',base,[step('p05.harmonic_am_gap',a,b,731.,2,512),eq]);assert not wrong_ok
    return {'case':case,'source':fp(x),'damaged':fp(damaged),'gap_frames':b-a,'pchip_applicability':'TESTED' if b-a<=32 else 'NOT_APPLICABLE_MAX32','raw_rmse':err(damaged,x),'inverse_only_rmse':err(base,x),'routes':results,'negative':{'hidden_event_local_rmse':err(y[a:b],hidden[a:b]),'wrong_frequency_completed':wrong_ok,'wrong_frequency_preserved_stage_input':bool(np.array_equal(wrong,base))}}

def vocal_case(lab,i):
    f=[196.,220.,261.63][i];case=f'vocal-{i}';x=np.zeros(N,'f4');target=x.copy();interiors=[];spans=[]
    for a,b,m in [(1000,18000,1.),(22000,42000,1.25)]:
        n=b-a;src=np.array([f*m*.965,f*m*1.025]);dst=src*2**(45/1200)
        # Independent analytic sum of a linear discrete frequency trajectory.
        k=np.arange(n,dtype=float)
        def waveform(freq):
            phase=2*np.pi*(k*freq[0]+(freq[1]-freq[0])*k*(k-1)/(2*(n-1)))/RATE
            return (.19*np.cos(phase)+.075*np.cos(2*phase)+.035*np.cos(3*phase)+.015*np.sin(phase)-.008*np.sin(2*phase)+.005*np.sin(3*phase)).astype('f4')
        x[a:b]=waveform(src);target[a:b]=waveform(dst)
        interiors.append(slice(a+480,b-480));spans.append(step('p01.chirp_correct',a,b,src,dst,3,480))
    # Explicit generated unvoiced bursts, untouched by the pitch stages.
    burst=slice(19000,21000);x[burst]=(tone(6500,.28,n=2000)*np.hanning(2000)).astype('f4');target[burst]=x[burst]
    corrected,ok=lab.chain(case,'pitch',x,spans);assert ok
    ds=step('p04.relative_energy_deess',relative_deess.Settings(absolute_db=-40,relative_db=-12,ratio=4,max_cut_db=12))
    comp=step('p04.sliding_peak_compressor',settings=r44_peak_compressor.Settings(threshold_db=-19,ratio=3,attack_ms=3,release_ms=80))
    results={}
    for label,steps in [('deess-compress',[ds,comp]),('compress-deess',[comp,ds]),('compress-only',[comp])]:
        y,ok=lab.chain(case,label,corrected,steps);assert ok
        results[label]={'burst_rms':rms(y[burst]),'voiced_rms':rms(np.concatenate([y[s] for s in interiors])),'peak':peak(y),'grid16':grid(y),'burst_change_db':float(20*np.log10(max(rms(y[burst]),1e-12)/rms(x[burst])))}
    # Model-mismatch must terminate; no silently compressed failure audio.
    bad=x.copy();bad[1000:18000]+=(.12*np.random.default_rng(100+i).normal(size=17000)).astype('f4');assert peak(bad)<1
    fail,ok=lab.chain(case,'off_model',bad,[spans[0],ds,comp]);assert not ok
    return {'case':case,'source':fp(x),'analytic_target':fp(target),'interior_before_rmse':err(np.concatenate([x[s] for s in interiors]),np.concatenate([target[s] for s in interiors])),'interior_after_rmse':err(np.concatenate([corrected[s] for s in interiors]),np.concatenate([target[s] for s in interiors])),'pitch_unvoiced_exact':bool(np.array_equal(corrected[burst],x[burst])),'routes':results,'negative':{'off_model_stopped':not ok,'preserved_stage_input':bool(np.array_equal(fail,bad))}}

def mix_case(lab,i):
    f=[375,500,625][i];case=f'mix-{i}';t=np.arange(N)/RATE
    env=np.repeat([.65,1.,.8,1.],N//4)
    lead=(tone(f,.34)*env).astype('f4');back=(tone(f,.22)+tone(3000,.20)).astype('f4');raw=(lead+back).astype('f4')
    cap=.45;endcap=.4
    carved,ok=lab.chain(case,'carve',back,[step('p04.spectral_carve',lead,2.,18.,1024)]);assert ok
    results={}
    for label,bg in [('budget-only',back),('carve-budget',carved)]:
        y,ok=lab.chain(case,label,lead,[step('p04.priority_peak_mix',bg,cap,960)]);assert ok
        mixed=y.copy()
        for lname,lim in [('local',step('p04.oversampled_domain_limit',endcap,120,480)),('global',step('p04.uniform_peak_headroom',20*np.log10(endcap)))]:
            z,ok=lab.chain(case,label+'-'+lname,y,[lim,step('p04.tpdf_dither',16,88+i)]);assert ok
            final_peak=grid(z)
            results[label+'-'+lname]={'mix_sample_peak':peak(mixed),'final_grid16':final_peak,'overlap_amplitude':amp(z,f),'nonoverlap_amplitude':amp(z,3000),'reference_nonoverlap_amplitude':amp(back,3000),'final_rms':rms(z),'final_pcm':fp(z),'over_final_grid_target':final_peak>endcap}
    bad,ok=lab.chain(case,'unfeasible-foreground',lead,[step('p04.priority_peak_mix',back,.2,960),step('p04.tpdf_dither',16,88+i)]);assert not ok
    return {'case':case,'lead':fp(lead),'background':fp(back),'raw_peak':peak(raw),'raw_grid16':grid(raw),'routes':results,'negative':{'foreground_over_budget_stopped':not ok,'foreground_exact':bool(np.array_equal(bad,lead))}}

def run():
    lab=Lab();cases=[f(lab,i) for f in (repair_case,vocal_case,mix_case) for i in range(3)]
    return {'format':'audio-kg-r44-synthetic-use-lab/1','base_head':PARENT,'candidate_catalog_sha256':sha((ROOT/'CAPABILITIES.json').read_bytes()),'association_sha256':sha((ROOT/'ASSOCIATIONS.json').read_bytes()),'recipe_sha256':sha(Path(__file__).read_bytes()),'scope':'ACTUAL_LOCAL_GENERATED_MUSIC_FIXTURES_NOT_REAL_SONG','execution_authority':False,'quality':'NOT_ASSESSED','runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},'cases':cases,'calls':lab.rows,'unique_algorithms':sorted(set(r['candidate'] for r in lab.rows))},lab.elapsed

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['run','verify']);a=p.parse_args();r,t=run()
    if a.action=='verify':
        old=json.loads((Path(__file__).parent/'RESULTS.json').read_text());assert old==r,'exact replay mismatch';print(json.dumps({'exact_replay':True,'cases':len(r['cases']),'calls':len(r['calls']),'unique_algorithms':len(r['unique_algorithms'])}))
    else:print(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False))
