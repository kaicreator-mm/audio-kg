"""Fixed source-free paired diagnostics; prints evidence, never writes audio."""
import json, time, resource, platform
import scipy
from alignment import *
from test_alignment import tone,amp

def db(a): return float(20*np.log10(max(a,1e-20)))
def measure_if(x): return np.diff(np.unwrap(np.angle(signal.hilbert(x.astype(float)))))*SR/(2*np.pi)
def tilt_error(x,ref):
    f,p=signal.welch(x.astype(float),SR,nperseg=4096); _,q=signal.welch(ref.astype(float),SR,nperseg=4096); centers=250*2**(np.arange(13)/3); d=[]
    for c in centers:
        m=(f>=c*2**(-1/6))&(f<c*2**(1/6)); d.append(10*np.log10(p[m].sum()/q[m].sum()))
    d=np.array(d); return float(np.sqrt(np.mean((d-d.mean())**2)))
def fft_delay(x,d):
    whole=int(np.floor(d)); frac=d-whole; k=np.arange(-64,65); h=np.sinc(k-frac)*np.kaiser(129,8.); h/=h.sum(); z=signal.fftconvolve(np.pad(x.astype(float),(544,544)),h,mode='same'); return finish(x,z[544-whole:544-whole+len(x)])
def main():
    out={}; rows=[]; t=np.arange(96000)/SR; sl=slice(4800,-4800)
    for f in [160,220,330]:
        for off in [-5,5]:
            target=f+10*t; x=(.2*np.cos(2*np.pi*((f+off)*t+5*t*t))).astype(np.float32); r=contour_correct(x,target); assert r.status=='RENDERED'; a=measure_if(x)[sl]; b=measure_if(r.audio)[sl]; truth=(target[:-1]+target[1:])*.5; rows.append(dict(f=f,offset=off,before_median_hz=float(np.median(abs(a-truth[sl]))),after_median_hz=float(np.median(abs(b-truth[sl]))),after_p95_hz=float(np.quantile(abs(b-truth[sl]),.95)),frames=len(r.audio)))
    out['contour']=rows; out['contour_negative']={'harmonic_status':contour_correct(tone(220)+tone(440,a=.1),np.full(96000,220.)).status}
    rows=[]
    for seed in [10,11,12]:
        x=(np.random.default_rng(seed).normal(size=96000)*.04).astype(np.float32); ref=signal.sosfilt(signal.butter(1,1000,fs=SR,output='sos'),x).astype(np.float32); r=reference_tilt(x,ref); assert r.status=='RENDERED'; rows.append(dict(seed=seed,before=tilt_error(x,ref),after=tilt_error(r.audio,ref)))
    out['tilt']=rows
    # Wrong reference: clean x is already target; choose intentionally low-passed reference.
    out['tilt_negative']={'wrong_reference_clean_shape_error':tilt_error(r.audio,x)}
    rows=[]
    for f in [500,1000,4000]:
        for d in [-3.5,3.5]:
            x=tone(f); y=fractional_delay(x,d).audio; truth=tone(f,phase=-2*np.pi*f*d/SR); rounded=tone(f,phase=-2*np.pi*f*round(d)/SR); rows.append(dict(f=f,delay=d,rmse=float(np.sqrt(np.mean((y[100:-100]-truth[100:-100])**2))),rounded_rmse=float(np.sqrt(np.mean((rounded[100:-100]-truth[100:-100])**2)))))
    out['delay']=rows; x=np.zeros(48000,np.float32); x[-1]=.8; y=fractional_delay(x,5).audio; out['delay_negative']={'edge_impulse_original_peak':float(np.max(abs(x))),'delayed_peak':float(np.max(abs(y)))}
    rows=[]
    for f in [50,1000]:
        x=tone(f,a=.5); a=sidechain_compress(x,highpass_hz=0); b=sidechain_compress(x); sl2=slice(48000,None); rows.append(dict(f=f,unweighted_db=db(amp(a.audio,f,sl2)/amp(x,f,sl2)),weighted_db=db(amp(b.audio,f,sl2)/amp(x,f,sl2)),weighted_status=b.status))
    out['compress']=rows; x=tone(50,a=.5)+tone(1000,a=.35); y=sidechain_compress(x).audio; out['compress_negative']={'mixed_low_attenuation_db':db(amp(y,50,sl2)/amp(x,50,sl2))}
    rows=[]
    for f in [50,55,60]:
        x=tone(f)+tone(2*f,a=.1)+tone(733,a=.15); y=harmonic_hum(x,f).audio; rows.append(dict(f=f,hum_db=db(amp(y,f)/amp(x,f)),target_db=db(amp(y,733)/amp(x,733))))
    out['hum']=rows; x=tone(100); out['hum_negative']={'legitimate_same_frequency_db':db(amp(harmonic_hum(x).audio,100)/amp(x,100))}
    x=(np.random.default_rng(5).normal(size=480000)*.06).astype(np.float32); a=[];b=[];diff=[]
    for i in range(7):
        result={}
        for name,fn in ([('fft',fft_delay),('direct',fractional_delay)] if i%2==0 else [('direct',fractional_delay),('fft',fft_delay)]):
            start=time.perf_counter(); r=fn(x,3.5); elapsed=time.perf_counter()-start; assert r.status=='RENDERED'; result[name]=r.audio; (a if name=='fft' else b).append(elapsed)
        diff.append(float(np.max(abs(result['fft']-result['direct']))))
    out['optimization']={'fft_median_s':float(np.median(a)),'direct_median_s':float(np.median(b)),'max_pcm_delta':max(diff),'fft_seconds':a,'direct_seconds':b,'ratio':float(np.median(a)/np.median(b))}; out['runtime']={'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'combined_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}; print(json.dumps(out,indent=2,allow_nan=False))
if __name__=='__main__': main()
