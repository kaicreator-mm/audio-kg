"""Deterministic synthetic diagnostic; no natural quality assertion."""
import json, time, resource
from pathlib import Path
import numpy as np
from scipy import signal
from events import *
from test_events import tone,noise
from baseline_preopt import periodic_granular_pitch as old

def db(a,b):return float(20*np.log10(np.linalg.norm(a)/np.linalg.norm(b)))
def freq(x):
    z=x[12000:-12000];p=np.log(np.maximum(abs(fft.rfft(z*signal.windows.hann(len(z)))),1e-20)); k=int(np.argmax(p));d=.5*(p[k-1]-p[k+1])/(p[k-1]-2*p[k]+p[k+1]);return (k+d)*SR/len(z)
rows={'pitch':[], 'events':[], 'compress':[]}
for f in (110,220,330):
    for c in (-200,200):
        x=tone(f,.25);r=periodic_granular_pitch(x,f,c);assert r.status=='RENDERED';rows['pitch'].append(dict(f=f,c=c,error_cents=1200*np.log2(freq(r.audio)/(f*2**(c/1200))),frames=len(r.audio)))
for seed in (1,2,3):
    for name,fn,base,burst in [('deess',noise_deess,tone(500,.025),.08*noise(4700,9500,seed=seed)),('low',transient_low_cut,tone(600,.04),tone(60,.35)),('breath',noise_breath_control,tone(220,.03),.035*noise(500,8000,seed=seed))]:
        x=base.copy();a,b=24000,33600;x[a:b]=burst[a:b] if name=='breath' else x[a:b]+burst[a:b];r=fn(x);assert r.status=='RENDERED';mask=np.ones(len(x),bool)
        for l,h in r.spans:mask[l:h]=False
        rows['events'].append(dict(name=name,seed=seed,spans=r.spans,core_cut_db=-db(r.audio[26000:31000],x[26000:31000]),outside_exact=bool(np.array_equal(r.audio[mask],x[mask]))))
for amp in (.1,.3,.6):
    x=tone(500,amp);r=feedback_compress(x);i=20*np.log10(np.std(x[-24000:]));o=20*np.log10(np.std(r.audio[-24000:]));goal=i if i<-24 else -24+(i+24)/4;rows['compress'].append(dict(amp=amp,input_db=i,output_db=o,ideal_db=goal,error_db=o-goal))
# identical acoustic proxies have no semantic identity: legitimate instrument/noise/bass can be edited.
x=tone(600,.04);x[24000:33600]+=tone(60,.35)[24000:33600];r=transient_low_cut(x);rows['negative_bass_cut_db']=-db(r.audio[26000:31000],x[26000:31000])
x=tone(220,.03);x[24000:33600]=(.035*noise(500,8000)[24000:33600]).astype(np.float32);rows['negative_noise_instrument_cut_db']=-db(noise_breath_control(x).audio[26000:31000],x[26000:31000])
x=tone(500,.02);x[24000:26400]=tone(500,.9)[24000:26400];r=feedback_compress(x);rows['feedback_initial_5ms_peak']=float(np.max(np.abs(r.audio[24000:24240])))
x=tone(220,.25,480000);times=[[],[]];deltas=[]
for _ in range(5):
    t=time.perf_counter();a=old(x,220,200);times[0].append(time.perf_counter()-t);t=time.perf_counter();b=periodic_granular_pitch(x,220,200);times[1].append(time.perf_counter()-t);assert a.status==b.status=='RENDERED';deltas.append(float(np.max(np.abs(a.audio-b.audio))))
rows['optimization']=dict(old_median=float(np.median(times[0])),new_median=float(np.median(times[1])),max_delta=max(deltas),raw=times)
rows['rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
print(json.dumps(rows,indent=2,default=float));Path('evidence.json').write_text(json.dumps(rows,indent=2,default=float)+'\n')
