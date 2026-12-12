"""Source-free paired observations; stdout only, no historic evidence overwrite."""
import json,time,resource
import numpy as np
from scipy import fft,signal
from utilities import pitch_track,onset_flux,downward_expand,stereo_width,multisine_gap,_flux_frames
from test_utilities import tone,rms

def db(a,b):return float(20*np.log10(max(a,1e-30)/max(b,1e-30)))
def scalar_flux(z):
    w=signal.windows.hann(1024,sym=False);prev=None;out=[]
    for k in range(0,len(z)-1024+1,256):
        m=np.log1p(100*np.abs(fft.rfft(z[k:k+1024]*w))/w.sum())
        out.append(float(np.mean(np.maximum(m-(m if prev is None else prev),0))));prev=m
    return np.array(out)
def main():
    data={};rows=[]
    for a,b in [(110,220),(180,330),(220,440)]:
        x=np.r_[tone(a,24000),tone(b,24000)];r=pitch_track(x);v=r.detail['frames']; p=[float(np.median([t['hz'] for t in v if lo<t['frame']<hi])) for lo,hi in [(3000,20000),(28000,45000)]]; rows.append(dict(truth=[a,b],estimates=p,max_error_hz=max(abs(p[0]-a),abs(p[1]-b)),unchanged=bool(np.array_equal(x,r.audio))))
    data['pitch']=rows;data['octave_negative']=float(np.median([v['hz'] for v in pitch_track(tone(440)).detail['frames']]))
    rows=[]
    for a,b in [(10000,30000),(12000,32000),(14000,34000)]:
        x=np.zeros(48000,np.float32);x[a:a+4000]=tone(1300,4000);x[b:b+4000]=tone(1900,4000);r=onset_flux(x);rows.append(dict(truth=[a,b],proposals=r.detail['frames'],max_nearest_error_frames=max(min(abs(i-j) for i in r.detail['frames']) for j in [a,b]),unchanged=bool(np.array_equal(x,r.audio))))
    data['onsets']=rows
    rows=[]
    for a in [.01,.02,.04]:
        x=np.r_[tone(500,48000,a),tone(500,48000,.4)];y=downward_expand(x).audio;rows.append(dict(amplitude=a,quiet_cut_db=db(rms(y[24000:48000]),rms(x[24000:48000])),loud_cut_db=db(rms(y[72000:]),rms(x[72000:]))))
    data['expander']=rows
    rows=[]
    for w in [0,.5,1.5]:
        m=tone(440);s=tone(730,amp=.1);x=np.column_stack([m+s,m-s]);y=stereo_width(x,w).audio;rows.append(dict(width=w,mid_error=float(np.max(np.abs(y.mean(axis=1)-m))),side_ratio=rms((y[:,0]-y[:,1])*.5)/rms(s)))
    data['width']=rows
    rows=[]
    for f,g in [(220,480),(440,730),(600,1300)]:
        x=tone(f)+tone(g,amp=.1);z=x.copy();z[12000:12300]=0;y=multisine_gap(z,(12000,12300),[f,g]).audio;rows.append(dict(frequencies=[f,g],gap_before_rmse=rms((z-x)[12000:12300]),gap_after_rmse=rms((y-x)[12000:12300]),outside_exact=bool(np.array_equal(z[:12000],y[:12000]) and np.array_equal(z[12300:],y[12300:]))))
    data['gap']=rows
    x=tone(440);clean=x.copy();clean[12000:12300]+=tone(800,300,.2);z=clean.copy();z[12000:12300]=0;r=multisine_gap(z,(12000,12300),[440]);data['gap_hidden_negative_rmse']=rms((r.audio-clean)[12000:12300])
    z=np.random.default_rng(2020).normal(0,.05,480000);a=scalar_flux(z);b=_flux_frames(z);times=[[],[]]
    for _ in range(5):
        for i,fn in enumerate((scalar_flux,_flux_frames)):
            t=time.perf_counter();fn(z);times[i].append(time.perf_counter()-t)
    data['flux_optimization']={'scalar_median_s':float(np.median(times[0])),'batch_median_s':float(np.median(times[1])),'max_score_difference':float(np.max(np.abs(a-b))),'frames':len(a)}
    data['peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(data,indent=2))
if __name__=='__main__':main()
