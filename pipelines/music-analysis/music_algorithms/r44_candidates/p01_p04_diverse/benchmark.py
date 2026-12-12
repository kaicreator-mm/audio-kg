"""Source-free reproducible diagnostic; never a natural-quality score."""
import json,time,resource,sys
from pathlib import Path
import numpy as np
from scipy import signal
from diverse import *
from test_diverse import tone,rms,db
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p02_p03'))
from algorithms import phase_vocoder
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p04_fir_eq'))
from r44_fir_eq import Band,render as linear_eq

def centroid(x):
    z=x[12000:-12000]; f=np.fft.rfftfreq(len(z),1/SR); p=abs(np.fft.rfft(z*np.hanning(len(z))))**2; mask=(f>=300)&(f<=3500);return float(f[mask]@p[mask]/p[mask].sum())
def amplitude(x,f):
    t=np.arange(len(x))/SR;return abs(2*np.mean(x*np.exp(-2j*np.pi*f*t)))
def peak(x):
    z=x[12000:-12000]; f=np.fft.rfftfreq(len(z),1/SR);return float(f[np.argmax(abs(np.fft.rfft(z*np.hanning(len(z)))))] )
def main():
    rows={}
    vals=[]
    for f in (120,200,280):
        x=tone(f)+tone(2*f,a=.1)+tone(3*f,a=.05); y=harmonic_expression(x,f,20,5,3);assert y.status=='RENDERED'; out=[]
        for k in (1,2,3):
            sos=signal.butter(4,[k*f-.35*f,k*f+.35*f],btype='bandpass',fs=SR,output='sos'); a=signal.hilbert(signal.sosfiltfilt(sos,y.audio.astype(float)));inst=np.diff(np.unwrap(np.angle(a)))*SR/(2*np.pi); cents=1200*np.log2(np.maximum(inst,1)/(k*f)); t=np.arange(len(inst))/SR; core=slice(12000,-12000); out.append(float(2*abs(np.mean(cents[core]*np.exp(-2j*np.pi*5*t[core])))))
        vals.append(dict(f0=f,depth_estimates=out))
    rows['expression']=vals
    vals=[]
    for f in (100,120,160):
        x=sum(tone(f*k,a=.035*np.exp(-((f*k-1200)/600)**2)) for k in range(1,26));c=centroid(x)
        for ratio in (.9,1.1):
            y=lpc_formant_warp(x,f,ratio);assert y.status=='RENDERED';vals.append(dict(f0=f,ratio=ratio,source_centroid=c,output_centroid=centroid(y.audio)))
    rows['lpc']=vals
    vals=[]
    for f in (110,220,440):
        x=tone(f)+tone(2*f,a=.07)+tone(3*f,a=.04)
        for s in (.85,1.15):
            a=phase_vocoder(x,s);b=locked_phase_vocoder(x,s);assert a.status==b.status=='RENDERED';vals.append(dict(f0=f,stretch=s,base_hz=peak(a.audio),locked_hz=peak(b.audio),frames=len(b.audio),rms_ratio=float(rms(b.audio)/rms(a.audio))))
    rows['pv']=vals
    x=np.zeros(96000,np.float32);x[48000]=.5; a=phase_vocoder(x,1.1);b=locked_phase_vocoder(x,1.1);rows['pv_impulse']={'base_offset':int(np.argmax(abs(a.audio))-52800),'locked_offset':int(np.argmax(abs(b.audio))-52800)}
    vals=[]
    for f in (500,1000,4000):
        for g in (-6,6):
            x=tone(f); a,receipt=linear_eq(x,[Band(f,1,g)]); b=minimum_phase_eq(x,f,1,g);assert b.status=='RENDERED' and receipt['state']=='RENDERED';vals.append(dict(hz=f,target=g,linear_db=float(db(a[12000:-12000],x[12000:-12000])),minimum_db=float(db(b.audio[12000:-12000],x[12000:-12000])),response_max_error=minimum_phase_design(f,1,g)[1]))
    rows['minphase']=vals
    x=np.zeros(96000,np.float32);x[48000]=.3; a,_=linear_eq(x,[Band(1000,1,6)]);b=minimum_phase_eq(x,1000,1,6);rows['minphase_impulse']={'linear_pre_peak':float(np.max(abs(a[:48000]))),'minimum_pre_peak':float(np.max(abs(b.audio[:48000]))),'min_post_peak':float(np.max(abs(b.audio[48000:])))}
    vals=[]
    for f in (1000,2000,4000):
        x=tone(f,a=.4)+tone(200,a=.08);y=causal_dynamic_eq(x,f,1,-30,4);assert y.status=='RENDERED';sl=slice(48000,None);vals.append(dict(hz=f,target_db=float(20*np.log10(amplitude(y.audio[sl],f)/amplitude(x[sl],f))),protected_db=float(20*np.log10(amplitude(y.audio[sl],200)/amplitude(x[sl],200)))))
    rows['dynamic']=vals
    # Compare nearest-peak selection kernels, same tie break; not end-to-end speedup.
    rng=np.random.default_rng(14);bins=np.arange(1025);ps=[np.sort(rng.choice(bins,80,replace=False)) for _ in range(400)]
    def brute(p):return p[np.argmin(abs(bins[:,None]-p),axis=1)]
    def indexed(p):
        r=np.clip(np.searchsorted(p,bins),0,len(p)-1);l=np.maximum(r-1,0);return p[np.where(abs(bins-p[l])<=abs(bins-p[r]),l,r)]
    times=[[],[]]
    for i in range(5):
        for j,fn in ((0,brute),(1,indexed)) if i%2==0 else ((1,indexed),(0,brute)):
            t=time.perf_counter(); out=[fn(p) for p in ps];times[j].append(time.perf_counter()-t)
            if j==0: ref=out
            else: result=out
        assert all(np.array_equal(a,b) for a,b in zip(ref,result))
    rows['nearest_kernel']={'brute_median_s':float(np.median(times[0])),'indexed_median_s':float(np.median(times[1])),'exact_rows':400,'peak_matrix_elements':1025*80,'indexed_vector_elements':1025}
    rows['rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
