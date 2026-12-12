"""Source-free paired measurement; values are not natural music quality estimates."""
import json,time,statistics,resource,platform
from test_extended import tone,noise,amp,db,rmse,harmonic,resonator,shape,ref_pair,dct_fixture
from extended import *
from extended import _hampel_scalar,_hampel_median

def run():
    rows={};neg={}
    rows['hps']=[{'truth':f,'estimate':harmonic_product_f0(harmonic(f)).detail['f0']} for f in (125,200,320)]
    neg['hps_sparse']=harmonic_product_f0(tone()).status
    rows['phase']=[{'truth':f,'estimate':partial_phase_frequency(tone(f)).detail['frequency_hz']} for f in (217,220,226)]
    neg['phase_wrong_partial']=partial_phase_frequency(tone(420),220).status
    x=tone();a=np.arange(240,47760,240);rr=[]
    for period in (200,240,300):
        b=np.arange(240,47760,period);r=epoch_resynthesis(x,a,b,240);v=r.audio[6000:42000];rr.append({'period':period,'status':r.status,'frames':len(r.audio),'target_hz':SR/period,'target_amp':float(amp(v,SR/period)),'source_amp':float(amp(v,200))})
    rows['epochs']=rr;neg['epoch_wrong_marks_rmse']=rmse(epoch_resynthesis(x,a,a+60,240).audio,x)
    rows['lpc']=[{'seed':k,'poles':lpc_pole_observe(resonator(k)).detail['hz']} for k in (29,30,31)]
    neg['lpc_tone_poles']=lpc_pole_observe(tone()).detail['hz']
    rr=[]
    for f in (300,1000,5000):
        r=erb_band_observe(tone(f));i=int(np.argmax(r.detail['power']));rr.append({'hz':f,'band':r.detail['edges'][i:i+2],'power':sum(r.detail['power'])})
    rows['erb']=rr;neg['erb_below_band_power']=sum(erb_band_observe(tone(20)).detail['power'])
    rr=[]
    for seed in (29,30,31):
        x,q=ref_pair(seed);r=minimum_phase_reference(x,q);rr.append({'seed':seed,'before':rmse(shape(x),shape(q)),'after':rmse(shape(r.audio),shape(q)),'status':r.status})
    rows['reference']=rr;neg['reference_wrong_shape_rmse']=rmse(shape(minimum_phase_reference(x,noise(33,a=.08)).audio),shape(q))
    rows['splice']=[{'center':c,'frame':zero_crossing_splice(tone(),c,30).detail['frame']} for c in (125,239,365)]
    neg['splice_constant']=zero_crossing_splice(np.full(48000,.1,np.float32),125,30).status
    rr=[]
    for d in (-37,13,120):
        x=noise();q=np.zeros_like(x)
        if d>0:q[d:]=x[:-d]
        else:q[:d]=x[-d:]
        r=normalized_overlap_lag(q,x);rr.append({'truth':d,'lag':r.detail.get('lag'),'score':r.detail.get('score'),'status':r.status})
    rows['lag']=rr;neg['lag_periodic']=normalized_overlap_lag(tone(),tone(),480).status
    rows['ola']=[]
    for s in (.8,1.1,1.2):
        x=tone(100);r=fixed_ola_stretch(x,s);rows['ola'].append({'ratio':s,'frames':len(r.audio),'status':r.status,'rms':float(np.std(r.audio.astype(float))),'tone_amp':float(amp(r.audio[4800:-4800],100))})
    neg['ola_tone_220_amp']=float(amp(fixed_ola_stretch(tone(220),1.2).audio[4800:-4800],220))
    rr=[]
    for d in (-3.5,.5,5.25):
        x=tone(440);q=(.2*np.sin(2*np.pi*440*(np.arange(len(x))-d)/SR)).astype(np.float32);r=cubic_fractional_delay(x,d);baseline=cubic_fractional_delay(x,round(d));rr.append({'delay':d,'rounded_rmse':rmse(baseline.audio[20:-20],q[20:-20]),'cubic_rmse':rmse(r.audio[20:-20],q[20:-20])})
    rows['delay']=rr;neg['delay_high_frequency_gain_db']=db(np.std(cubic_fractional_delay(tone(18000),.5).audio[20:-20]),np.std(tone(18000)[20:-20]))
    x=tone(100)+tone(5000);rows['crossover']=[{'low_db':g,'measured_low':db(amp(linkwitz_riley_equalize(x,1000,g).audio[4800:],100),.2),'measured_high':db(amp(linkwitz_riley_equalize(x,1000,g).audio[4800:],5000),.2)} for g in (-3,-6,-9)]
    neg['crossover_unity_waveform_rmse']=rmse(linkwitz_riley_equalize(x,1000,0,0).audio,x)
    x=tone(200)+tone(6000);rows['duck']=[{'cut':g,'high_db':db(amp(multiband_sidechain_duck(x,tone(300,a=.4),cut_db=g).audio[4800:-4800],6000),.2),'low_db':db(amp(multiband_sidechain_duck(x,tone(300,a=.4),cut_db=g).audio[4800:-4800],200),.2)} for g in (3,6,9)]
    neg['duck_wrong_reference_high_db']=db(amp(multiband_sidechain_duck(tone(6000),tone(300,a=.4)).audio[4800:-4800],6000),.2)
    x=tone(a=.01);x[:12000]=tone(n=12000,a=.4);rows['gate']=[{'cut':g,'hold_rmse':rmse(hold_release_gate(x,cut_db=g).audio[12000:14400],x[12000:14400]),'tail_db':db(np.std(hold_release_gate(x,cut_db=g).audio[-4800:]),np.std(x[-4800:]))} for g in (6,12,18)]
    neg['gate_wanted_quiet_db']=db(np.std(hold_release_gate(tone(a=.01)).audio[-4800:]),np.std(tone(a=.01)[-4800:]))
    rows['compress']=[]
    for a in (.2,.35,.5):
        x=tone(a=a);r=rms_lookahead_compress(x);rows['compress'].append({'amplitude':a,'gain_db':db(np.std(r.audio[4800:43200]),np.std(x[4800:43200]))})
    x=tone(a=.05);x[24000:26400]=tone(n=2400,a=.8);neg['compress_pre_onset_db']=db(np.std(rms_lookahead_compress(x).audio[23760:24000]),np.std(x[23760:24000]))
    rows['allpass']=[]
    for f in (300,3000,6000):
        x=np.column_stack([tone(f)]*2);r=stereo_allpass_decorrelate(x);v=r.audio[4800:].astype(float);rows['allpass'].append({'hz':f,'corr':float(np.corrcoef(v.T)[0,1]),'max_rms_error':float(np.max(abs(np.std(v,axis=0)-np.std(x[4800:].astype(float),axis=0)))),'downmix_db':db(np.std(v.mean(axis=1)),np.std(x[4800:,0].astype(float)))})
    neg['allpass_downmix_6k_db']=rows['allpass'][-1]['downmix_db']
    x=np.column_stack([tone(100)+tone(5000)]*2);rows['balance']=[]
    for g in (-3,-6,-9):
        r=frequency_selective_balance(x,800,g,g);v=r.audio[4800:-4800];rows['balance'].append({'gain':g,'low_right_db':db(amp(v[:,1],100),.2),'high_left_db':db(amp(v[:,0],5000),.2),'protected_high_right_db':db(amp(v[:,1],5000),.2)})
    neg['balance_intentional_low_right_db']=rows['balance'][-1]['low_right_db']
    rows['hampel']=[]
    for s in (10000,15000,20000):
        x=tone();x[s]+=.6;r=hampel_evidence(x);rows['hampel'].append({'injected':s,'hits':len(r.detail['frames']),'detected':s in r.detail['frames']})
    x=np.zeros(48000,np.float32);x[12000]=.6;neg['hampel_intended_impulse_detected']=12000 in hampel_evidence(x).detail['frames']
    x,v,s,e=dct_fixture();rows['dct']=[]
    for k in (4,8,12):
        r=sparse_dct_gap(v,s,e,keep=k);rows['dct'].append({'keep':k,'before':rmse(v,x),'after':rmse(r.audio,x),'outside_exact':bool(np.array_equal(r.audio[:s],v[:s]) and np.array_equal(r.audio[e:],v[e:]))})
    q=x.copy();q[s:e]+=.2;neg['dct_hidden_content_rmse']=rmse(sparse_dct_gap(v,s,e).audio,q)
    rows['median']=[]
    for f in (1500,3000,6000):
        x=tone(f);r=frequency_median_suppress(x);clean=noise(a=.03);v=clean+x;q=frequency_median_suppress(v);rows['median'].append({'hz':f,'cut_db':db(np.std(r.audio[4800:-4800]),np.std(x[4800:-4800])),'bins':r.detail['modified_bins'],'mixed_before_rmse':rmse(v,clean),'mixed_after_rmse':rmse(q.audio,clean)})
    neg['median_wanted_tone_db']=rows['median'][1]['cut_db']
    rows['smooth']=[]
    for k in (29,30,31):
        x=tone(150);v=x+noise(k);r=local_polynomial_smooth(v);rows['smooth'].append({'seed':k,'before':rmse(v,x),'after':rmse(r.audio,x),'improvement_db':db(rmse(v,x),rmse(r.audio,x))})
    neg['smooth_wanted_high_db']=db(np.std(local_polynomial_smooth(tone(18000)).audio[20:-20]),np.std(tone(18000)[20:-20]))
    x,v,s,e=dct_fixture();a=sparse_dct_gap(v,s,e);b=local_polynomial_smooth(a.audio);q=local_polynomial_smooth(x);composition={'before_rmse':rmse(local_polynomial_smooth(v).audio,q.audio),'after_rmse':rmse(b.audio,q.audio),'frames':len(b.audio),'repair_status':a.status,'smooth_status':b.status}
    v=noise(n=24013).astype(float);times=[[],[]];a=_hampel_scalar(v,5);b=_hampel_median(v,5)
    for k in range(5):
        for i in ((0,1) if k%2==0 else (1,0)):
            t=time.perf_counter();(_hampel_scalar if i==0 else _hampel_median)(v,5);times[i].append(time.perf_counter()-t)
    opt={'frames':len(v),'radius':5,'scalar_s':statistics.median(times[0]),'optimized_s':statistics.median(times[1]),'max_delta':float(np.max(abs(a-b))),'trials':times}
    return {'rows':rows,'negative':neg,'composition':composition,'optimization':opt,'runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':__import__('scipy').__version__,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},'scope':'synthetic-only; no actual source or natural quality qualification'}
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
