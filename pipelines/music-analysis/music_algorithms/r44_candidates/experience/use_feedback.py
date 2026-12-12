"""Actual source-free musical-phrase usage, exact local receipt and scoped successor.
No arbitrary runner, external locator ingestion, actual-song admission or auto-adoption.
"""
import platform
from pathlib import Path
import numpy as np
import scipy
from experience_index import ROOT, HERE, read_baseline, current_nodes, compare, advice, digest, sha

RECIPE = 'EX02-EX09-SYNTHETIC-PHRASE-1'
PAIRS = [
 ('p05.pchip_gap','p05.hermite_declick'),
 ('p05.haar_reference_shrink','p05.cycle_spun_haar'),
 ('p03.fractional_delay','p03.cubic_fractional_delay'),
 ('p04.mid_side_width','p04.bass_stereo_width'),
]
USED = sorted({i for p in PAIRS for i in p}|{'p04.explicit_gain_automation'})

def pcm_hash(x):
    # Shape and dtype are independently recorded; canonical bytes are little-endian PCM.
    import hashlib
    return hashlib.sha256(np.ascontiguousarray(x,dtype='<f4').tobytes()).hexdigest()

def rmse(a,b):
    return float(np.sqrt(np.mean((a.astype(float)-b.astype(float))**2)))

def describe(x):
    return {'sha256':pcm_hash(x),'frames':len(x),'channels':1 if x.ndim==1 else x.shape[1], 'sample_peak':float(np.max(np.abs(x)))}

def phrase():
    # Four generated notes with tapered envelopes, vibrato and harmonics, not a real recording.
    n=24000; parts=[]
    for hz in (220.,261.625565,329.627557,293.664768):
        t=np.arange(n)/48000.; a=np.minimum(1.,np.minimum(t/.02,(.5-t)/.035)); phase=2*np.pi*hz*t+.10*np.sin(2*np.pi*5*t)
        parts.append(a*(.22*np.sin(phase)+.05*np.sin(2*phase)+.025*np.sin(3*phase)))
    return np.concatenate(parts).astype(np.float32)

def run(b=None, live=None):
    b=read_baseline() if b is None else b
    live=current_nodes() if live is None else live
    delta=compare(b,live)
    if set(USED)&set(delta['changed']+delta['removed']):raise ValueError('stale recipe inputs')
    # Explicit local imports; no function names, paths or code from a feedback receipt are executed.
    import sys
    for name in ('p01_p05_library','p05_alternatives','p01_p05_adaptive','p01_p05_practical','p01_p05_alignment','p01_p05_extended','p01_p05_utilities','p01_p05_context'):
        sys.path.insert(0,str(ROOT/name))
    from library import pchip_gap
    from alternatives import hermite_declick
    from adaptive import wavelet_shrink,bass_stereo_width
    from practical import cycle_spun_haar
    from alignment import fractional_delay
    from extended import cubic_fractional_delay
    from utilities import stereo_width
    from context import gain_automation
    clean=phrase(); n=len(clean); t=np.arange(n)/48000.
    rows=[]
    def call(ident, fn, x, facts, args, truth=None, **kwargs):
        node=b['nodes'][ident]
        if Path(sys.modules[fn.__module__].__file__).resolve()!=(ROOT/node['source']['path']).resolve() or sha(ROOT/node['source']['path'])!=node['source']['sha256']:
            raise ValueError('call source mismatch')
        q=advice(b,live,node['unit'],facts,ident)['results'][0]
        before=pcm_hash(x); result=fn(x,*args,**kwargs); y=result.audio
        if pcm_hash(x)!=before or y.dtype!=np.float32 or y.shape!=x.shape or not np.isfinite(y).all():raise ValueError('unexpected output or input mutation')
        row={'candidate':ident,'source_sha256':node['source']['sha256'],'fingerprint':node['fingerprint'],'status':result.status,'reason':result.reason,'advice_status':q['status'],'rules':q['rules'],'facts_before_call':facts,'unknown_facts_before_call':q['unknown_facts'],'input':describe(x),'output':describe(y),'parameters':args_repr(args,kwargs),'fact_scope':'known generated fixture, not independent real-song truth','execution_authority':False}
        if truth is not None:row.update(reference=describe(truth),input_rmse=rmse(x,truth),output_rmse=rmse(y,truth))
        rows.append(row)
        return y,row
    # A gap within a sustained generated note; explicit interval known from injection.
    start,stop=30123,30139; broken=clean.copy();broken[start:stop]=0
    facts={'mask_verified':True,'model_matches_context':True}
    a,ra=call(PAIRS[0][0],pchip_gap,broken,facts,(start,stop),clean)
    c,rc=call(PAIRS[0][1],hermite_declick,broken,facts,([(start,stop)],),clean)
    outside=np.ones(n,bool);outside[start:stop]=False
    for y,r in ((a,ra),(c,rc)):
        r['local_rmse']=rmse(y[start:stop],clean[start:stop]);r['outside_exact']=bool(np.array_equal(y[outside],broken[outside]))
    # Non-neutral composition: downstream gain invalidates outside equality relative to original.
    z,rz=call('p04.explicit_gain_automation',gain_automation,a,{},([0,n-1],[-3.,-6.]))
    target=gain_automation(clean,[0,n-1],[-3.,-6.]).audio
    control=gain_automation(broken,[0,n-1],[-3.,-6.]).audio
    composition={'ordered_candidates':[PAIRS[0][0],'p04.explicit_gain_automation'],'target':describe(target),'control':describe(control),'output':describe(z),'control_rmse':rmse(control,target),'output_rmse':rmse(z,target),'intermediate_outside_exact':ra['outside_exact'],'final_outside_equals_original':bool(np.array_equal(z[outside],broken[outside])),'final_outside_equals_transformed_target':bool(np.array_equal(z[outside],target[outside]))}
    # Reference-based alternative comparison, same musical phrase and same noise realization.
    rng=np.random.default_rng(817);noise=(.035*rng.normal(size=n)).astype(np.float32);reference=(.035*rng.normal(size=n)).astype(np.float32);mix=(clean+noise).astype(np.float32)
    f={'reference_target_free':True,'reference_compatible':True}
    w,rw=call(PAIRS[1][0],wavelet_shrink,mix,f,(reference,),clean,strength=1.,levels=3)
    q,rq=call(PAIRS[1][1],cycle_spun_haar,mix,f,(reference,),clean,levels=3,shifts=4)
    bad,r_bad=call(PAIRS[1][1],cycle_spun_haar,mix,{'reference_target_free':False,'reference_compatible':False},(clean.copy(),),clean,levels=3,shifts=4)
    r_bad['control']='deliberate contaminated reference, diagnostic only'
    # Conditional exact overlap on integer delays, then fractional near high band.
    d=(.19*np.sin(2*np.pi*700*t)+.09*np.sin(2*np.pi*14000*t)).astype(np.float32);f={'reference_compatible':True,'matched_comparator':True}
    ai,ri=call(PAIRS[2][0],fractional_delay,d,f,(3.,));bi,rj=call(PAIRS[2][1],cubic_fractional_delay,d,f,(3.,))
    af,rf=call(PAIRS[2][0],fractional_delay,d,f,(.5,));bf,rg=call(PAIRS[2][1],cubic_fractional_delay,d,f,(.5,))
    goal=(.19*np.sin(2*np.pi*700*(t-.5/48000))+.09*np.sin(2*np.pi*14000*(t-.5/48000))).astype(np.float32)
    for y,r in ((af,rf),(bf,rg)):r['interior_rmse_to_analytic_shift']=rmse(y[256:-256],goal[256:-256])
    # Same stereo signal and width value, but different spectral support.
    side=.08*np.sin(2*np.pi*100*t)+.06*np.sin(2*np.pi*2800*t)
    stereo=np.column_stack((clean+side,clean-side)).astype(np.float32);f={'intent_verified':True,'matched_comparator':True}
    u,ru=call(PAIRS[3][0],stereo_width,stereo,f,(0.5,));v,rv=call(PAIRS[3][1],bass_stereo_width,stereo,f,(0.5,),crossover_hz=180.)
    for y,r in ((u,ru),(v,rv)):
        r['mid_max_error']=float(np.max(np.abs(y.astype(float).mean(axis=1)-stereo.astype(float).mean(axis=1))))
        s=(y[:,0].astype(float)-y[:,1].astype(float))/2
        r['side_2800_amplitude']=float(2*abs(np.dot(s,np.exp(-2j*np.pi*2800*t)))/n)
    comparisons=[
      {'pair':list(PAIRS[0]),'same_input':True,'output_rmse_between_routes':rmse(a,c),'local_rmse':[ra['local_rmse'],rc['local_rmse']],'disposition':'DISTINCT_OUTPUT_ON_MATCHED_FIXTURE'},
      {'pair':list(PAIRS[1]),'same_input':True,'output_rmse_between_routes':rmse(w,q),'whole_rmse':[rw['output_rmse'],rq['output_rmse']],'disposition':'DISTINCT_OUTPUT_ON_MATCHED_FIXTURE'},
      {'pair':list(PAIRS[2]),'same_input':True,'integer_delay_exact_equal':bool(np.array_equal(ai,bi)),'fractional_rmse_between_routes':rmse(af,bf),'interior_rmse_to_analytic_shift':[rf['interior_rmse_to_analytic_shift'],rg['interior_rmse_to_analytic_shift']],'disposition':'INTEGER_FIXTURE_MATCH_FRACTIONAL_COUNTEREXAMPLE'},
      {'pair':list(PAIRS[3]),'same_input':True,'output_rmse_between_routes':rmse(u,v),'side_2800_amplitude':[ru['side_2800_amplitude'],rv['side_2800_amplitude']],'disposition':'DISTINCT_OUTPUT_ON_MATCHED_FIXTURE'},
    ]
    # Explicit assertions: do not emit a purported counterexample or successful workflow if not measured.
    if any(r['status']!='RENDERED' for r in rows) or any(not r.get('outside_exact',True) for r in rows):raise ValueError('unexpected rendering status')
    if not all(p.get('output_rmse_between_routes',p.get('fractional_rmse_between_routes',0))>1e-7 for p in comparisons):raise ValueError('counterexample not witnessed')
    if not comparisons[2]['integer_delay_exact_equal'] or not composition['output_rmse']<composition['control_rmse'] or composition['final_outside_equals_original'] or not composition['final_outside_equals_transformed_target']:raise ValueError('workflow boundary witness failed')
    return {'format':'audio-kg-r44-ex-local-receipt/1','recipe':RECIPE,'scope':'ACTUAL_LOCAL_SYNTHETIC_DSP_USE_NOT_REAL_SONG','baseline_head':b['baseline_head'],'baseline_sha256':sha(HERE/'BASELINE.json'),'recipe_sha256':sha(Path(__file__)),'runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},'rows':rows,'comparisons':comparisons,'composition':composition,'execution_authority':False,'quality':'NOT_ASSESSED'}

def args_repr(args,kwargs):
    def cv(v):
        if isinstance(v,np.ndarray):return {'pcm':describe(v)}
        if isinstance(v,(list,tuple)):return [cv(x) for x in v]
        return v
    return {'args':[cv(a) for a in args],'kwargs':{k:cv(v) for k,v in kwargs.items()}}
