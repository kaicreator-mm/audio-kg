"""Bounded source-free DSP prototypes, 48 kHz, no execution authority."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, ndimage, fft, linalg
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x,channels=1):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=(1 if channels==1 else 2) or (channels==2 and x.shape[1]!=2) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('finite normalized float32 48k .25–10s, declared channels')
    return x

def _num(x,a,b):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,float,np.integer,np.floating)) or not np.isfinite(x) or not a<=x<=b: raise ValueError('parameter bounds')
    return float(x)

def _int(x,a,b):
    if type(x) is not int or not a<=x<=b: raise ValueError('integer bounds')
    return x

def _copy(x,status,reason,**detail):return Result(x.copy(),status,reason,detail)
def _finish(x,y,**detail):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE',**detail)
    return Result(y.astype(np.float32),'RENDERED','OK',detail)


import shutil, subprocess
from scipy import interpolate
FFMPEG_VERSION='ffmpeg version 7.1.5-0+deb13u1'

def amdf_pitch(x, low_hz=80., high_hz=500.):
    """Stationary normalized absolute-difference lag minima; read-only."""
    x=_audio(x);lo=_num(low_hz,65,150);hi=_num(high_hz,250,700)
    v=x[len(x)//2:len(x)//2+4800].astype(float);n=len(v);lags=np.arange(int(np.ceil(SR/hi)),int(SR/lo)+1);span=n-lags[-1];a=v[:span];den=np.mean(abs(a))
    if den<1e-4:return _copy(x,'ABSTAIN','LOW_ENERGY')
    d=np.array([np.mean(abs(a-v[k:k+span]))/den for k in lags]);mins=signal.find_peaks(-d)[0];ok=mins[d[mins]<.16]
    if not len(ok):return _copy(x,'ABSTAIN','NO_PERIOD')
    j=ok[0];return _copy(x,'OBSERVED','AMDF',f0=SR/float(lags[j]),difference=float(d[j]))

def _ffmpeg(x,filters,target):
    exe=shutil.which('ffmpeg')
    if exe is None:return _copy(x,'ABSTAIN','FFMPEG_MISSING')
    try:
        ver=subprocess.run([exe,'-version'],capture_output=True,timeout=5,check=True).stdout.decode().splitlines()[0]
        if not ver.startswith(FFMPEG_VERSION+' '):return _copy(x,'ABSTAIN','FFMPEG_VERSION',version=ver)
        cmd=[exe,'-hide_banner','-loglevel','error','-nostdin','-threads','1','-filter_threads','1','-f','f32le','-ar',str(SR),'-ac','1','-i','pipe:0','-af',filters,'-f','f32le','-ar',str(SR),'-ac','1','pipe:1']
        raw=subprocess.run(cmd,input=x.astype('<f4',copy=False).tobytes(),capture_output=True,timeout=15,check=True).stdout
    except (OSError,subprocess.SubprocessError):return _copy(x,'ABSTAIN','FFMPEG_EXECUTION')
    if len(raw)%4:return _copy(x,'ABSTAIN','MALFORMED_PCM')
    y=np.frombuffer(raw,dtype='<f4');delta=target-len(y)
    if not len(y) or abs(delta)>2048:return _copy(x,'ABSTAIN','DURATION_MISMATCH',raw_frames=len(y),target=target)
    y=np.pad(y,(0,max(delta,0)))[:target]
    return _finish(x,y,version=ver,filter=filters,raw_frames=len(raw)//4,tail_adjustment=delta)

def ffmpeg_pitch(x, cents=100.):
    """Pinned FFmpeg resample/atempo pitch shift, explicit tail correction."""
    x=_audio(x);c=_num(cents,-300,300);rate=round(SR*2**(c/1200));ratio=rate/SR
    return _ffmpeg(x,f'asetrate={rate},aresample={SR},atempo={1/ratio:.12f}',len(x))

def spectral_shape(x):
    """Welch spectral centroid, spread and 85% power rolloff."""
    x=_audio(x);f,p=signal.welch(x.astype(float),SR,nperseg=4096)
    if p.sum()<1e-10:return _copy(x,'ABSTAIN','LOW_ENERGY')
    p=p/p.sum();c=float(f@p);return _copy(x,'OBSERVED','SPECTRAL_SHAPE',centroid=c,spread=float(np.sqrt(p@((f-c)**2))),rolloff=float(f[np.searchsorted(np.cumsum(p),.85)]))

def preemphasis(x, coefficient=.8):
    """Causal first difference coloration with explicit coefficient."""
    x=_audio(x);a=_num(coefficient,0,.95);return _finish(x,signal.lfilter([1,-a],[1],x.astype(float)),coefficient=a)

def periodicity_hnr(x, period=240):
    """Caller-period normalized correlation HNR proxy, not phonetic HNR."""
    x=_audio(x);p=_int(period,48,800);a=x[:-p].astype(float);b=x[p:].astype(float);a-=a.mean();b-=b.mean();den=np.linalg.norm(a)*np.linalg.norm(b)
    if den<1e-6:return _copy(x,'ABSTAIN','LOW_ENERGY')
    rho=float(np.clip(a@b/den,-1,1));v=np.clip(rho,1e-6,1-1e-6);return _copy(x,'OBSERVED','PERIODICITY_PROXY',rho=rho,hnr_db=float(10*np.log10(v/(1-v))))

def ffmpeg_tempo(x, ratio=1.2):
    """Pinned FFmpeg atempo; ratio is speed, not length multiplier."""
    x=_audio(x);r=_num(ratio,.8,1.25);return _ffmpeg(x,f'atempo={r:.12f}',round(len(x)/r))

def complex_onset(x, threshold=.4):
    """Complex spectral prediction deviation, normalized by frame energy."""
    x=_audio(x);thr=_num(threshold,.1,.9);n=1024;h=256;frames=np.lib.stride_tricks.sliding_window_view(x,n)[::h];z=fft.rfft(frames*np.hanning(n),axis=1);phase=np.angle(z);pred=abs(z[1:-1])*np.exp(1j*(2*phase[1:-1]-phase[:-2]));score=np.sum(abs(z[2:]-pred),axis=1)/(np.sum(abs(z[2:])+abs(pred),axis=1)+1e-12);valid=np.sum(abs(z[2:]),axis=1)>2;peaks=signal.find_peaks(np.where(valid,score,0.),height=thr,distance=3)[0]
    return _copy(x,'OBSERVED','COMPLEX_DEVIATION',frames=((peaks+2)*h+n//2).tolist(),scores=score[peaks].tolist())

def insert_pause(x, at, frames=4800, fade=240):
    """Explicit zero insertion, cosine fades within adjacent known support."""
    x=_audio(x);s=_int(at,480,len(x)-480);n=_int(frames,480,24000);f=_int(fade,1,480);v=x.copy();w=.5+.5*np.cos(np.linspace(0,np.pi,f));v[s-f:s]*=w;v[s:s+f]*=w[::-1];return _finish(x,np.concatenate([v[:s],np.zeros(n,np.float32),v[s:]]),inserted=n,source_edit=s,support=[s-f,s+f],suffix_offset=n)

def beat_phase(x, novelty, period=50):
    """Explicit supplied 100Hz novelty, fixed integer beat period; read-only."""
    x=_audio(x);p=_int(period,25,100);a=np.asarray(novelty,dtype=float)
    if a.ndim!=1 or len(a)!=round(len(x)/480) or not np.isfinite(a).all() or np.min(a)<0:raise ValueError('novelty geometry')
    if len(a)<3*p or np.ptp(a)<1e-8:return _copy(x,'ABSTAIN','INSUFFICIENT_CONTRAST')
    scores=np.bincount(np.arange(len(a))%p,weights=a,minlength=p)/np.bincount(np.arange(len(a))%p,minlength=p);j=int(np.argmax(scores));return _copy(x,'OBSERVED','FOLDED_PHASE',phase=j,period=p,contrast=float(scores[j]-np.median(scores)))

def biquad_peaking(x, hz=1000., q=1., gain_db=-6.):
    """Causal constant-Q RBJ-style peaking section."""
    x=_audio(x);f=_num(hz,80,12000);q=_num(q,.3,8);g=_num(gain_db,-12,12);A=10**(g/40);w=2*np.pi*f/SR;alpha=np.sin(w)/(2*q);b=[1+alpha*A,-2*np.cos(w),1-alpha*A];a=[1+alpha/A,-2*np.cos(w),1-alpha/A];return _finish(x,signal.lfilter(b,a,x.astype(float)),gain_db=g)

def butter_pass(x, hz=300., kind='highpass', order=4):
    """Causal Butterworth highpass or lowpass using stable SOS."""
    x=_audio(x);f=_num(hz,40,12000);o=_int(order,2,6)
    if kind not in ('highpass','lowpass'):raise ValueError('kind')
    sos=signal.butter(o,f,fs=SR,btype=kind,output='sos');return _finish(x,signal.sosfilt(sos,x.astype(float)),kind=kind,hz=f)

def sample_envelope_compress(x, threshold_db=-20., ratio=4., attack_ms=5., release_ms=80.):
    """Causal sample-wise squared-envelope one-pole attack/release compressor."""
    x=_audio(x);t=_num(threshold_db,-40,-6);r=_num(ratio,1,8);a=np.exp(-1/(SR*_num(attack_ms,1,50)/1000));b=np.exp(-1/(SR*_num(release_ms,10,300)/1000));power=x.astype(float)**2;env=np.empty(len(x));v=0.
    for i,u in enumerate(power):
        k=a if u>v else b;v=k*v+(1-k)*u;env[i]=v
    gain=10**(-np.maximum(10*np.log10(np.maximum(env,1e-12))-t,0)*(1-1/r)/20);return _finish(x,x*gain,min_gain=float(gain.min()),max_sample_peak=float(np.max(abs(x*gain))))

def _slew_kernel(g,rate):
    y=np.empty(len(g));y[0]=g[0]
    for i in range(1,len(g)):y[i]=y[i-1]+min(rate,max(-rate,g[i]-y[i-1]))
    return y

def slew_gain(x, target_db, max_db_per_second=60.):
    """Explicit sample-grid gain request with symmetric slew bound; no inferred gain."""
    x=_audio(x);g=np.asarray(target_db,dtype=float);rate=_num(max_db_per_second,6,240)/SR
    if g.shape!=x.shape or not np.isfinite(g).all() or np.any(abs(g)>18):raise ValueError('gain geometry')
    y=_slew_kernel(g,rate)
    return _finish(x,x*10**(y/20),max_slew=float(np.max(abs(np.diff(y)))*SR),unreached_db=float(np.max(abs(y-g))))

def stereo_correlation(x):
    """Mean-removed interchannel correlation and mono compatibility proxy."""
    x=_audio(x,2);v=x.astype(float);v-=v.mean(axis=0);den=np.linalg.norm(v[:,0])*np.linalg.norm(v[:,1]);
    if den<1e-7:return _copy(x,'ABSTAIN','LOW_ENERGY_CHANNEL')
    return _copy(x,'OBSERVED','STEREO_CORRELATION',rho=float(np.clip(v[:,0]@v[:,1]/den,-1,1)),mono_rms=float(np.sqrt(np.mean(np.mean(v,axis=1)**2))))

def crest_observe(x, block=2400):
    """Read-only block peak/RMS distribution, sample peak only."""
    x=_audio(x);b=_int(block,480,4800);v=x[:len(x)//b*b].astype(float).reshape(-1,b);r=np.sqrt(np.mean(v*v,axis=1));p=np.max(abs(v),axis=1);ok=r>1e-5
    if not ok.any():return _copy(x,'ABSTAIN','LOW_ENERGY')
    c=20*np.log10(p[ok]/r[ok]);return _copy(x,'OBSERVED','CREST',median_db=float(np.median(c)),p95_db=float(np.percentile(c,95)),excluded=len(x)-v.size)

def nlms_cancel(x, reference, taps=8, step=.25):
    """Aligned correlated interference reference, causal normalized LMS."""
    x=_audio(x);q=_audio(reference);p=_int(taps,2,32);mu=_num(step,.05,.6)
    if len(q)!=len(x):raise ValueError('clock')
    if np.mean(q.astype(float)**2)<1e-8:return _copy(x,'ABSTAIN','LOW_REFERENCE')
    a=np.lib.stride_tricks.sliding_window_view(np.pad(q.astype(float),(p-1,0)),p);w=np.zeros(p);y=np.empty(len(x));v=x.astype(float)
    for i,z in enumerate(a):
        e=v[i]-w@z;y[i]=e;w+=mu*e*z/(1e-5+z@z)
    return _finish(x,y,taps=p,final_weights=w.tolist())

def calibrated_fir_cancel(x, reference, calibration_end=12000, taps=8):
    """Fit an aligned interference transfer during explicit target-free prefix."""
    x=_audio(x);q=_audio(reference);p=_int(taps,2,32);c=_int(calibration_end,2400,len(x)-2400)
    if len(x)!=len(q):raise ValueError('clock')
    a=np.lib.stride_tricks.sliding_window_view(np.pad(q.astype(float),(p-1,0)),p);m=a[:c];w,res,rank,_=np.linalg.lstsq(m,x[:c].astype(float),rcond=1e-6)
    if rank<p or np.linalg.norm(w)>4:return _copy(x,'ABSTAIN','UNSUPPORTED_TRANSFER')
    return _finish(x,x.astype(float)-a@w,weights=w.tolist(),calibration_end=c)

def hankel_gap(x, start, end, rank=4, iterations=20):
    """Local low-rank Hankel alternating projection, exact known support."""
    x=_audio(x);s=_int(start,128,len(x)-129);e=_int(end,s+1,min(s+32,len(x)-128));r=_int(rank,2,8);it=_int(iterations,5,60);v=x[s-128:e+128].astype(float);n=len(v);mask=np.ones(n,bool);mask[128:128+e-s]=False;z=v.copy();z[~mask]=np.linspace(v[127],v[128+e-s],e-s+2)[1:-1];L=64;idx=np.arange(n-L+1)[:,None]+np.arange(L);counts=np.bincount(idx.ravel(),minlength=n)
    for _ in range(it):
        m=z[idx];u,d,h=np.linalg.svd(m,full_matrices=False);m=(u[:,:r]*d[:r])@h[:r];z=np.bincount(idx.ravel(),weights=m.ravel(),minlength=n)/counts;z[mask]=v[mask]
    y=x.astype(float).copy();y[s:e]=z[~mask];return _finish(x,y,rank=r,iterations=it,support=[s,e])

def kalman_smooth(x, process_var=1e-5, noise_var=1e-3):
    """Scalar random-walk Kalman filter plus RTS smoothing; offline."""
    x=_audio(x);q=_num(process_var,1e-7,.01);r=_num(noise_var,1e-6,.05);v=x.astype(float);n=len(v);m=np.empty(n);p=np.empty(n);m[0]=v[0];p[0]=r
    for i in range(1,n):
        pred=p[i-1]+q;k=pred/(pred+r);m[i]=m[i-1]+k*(v[i]-m[i-1]);p[i]=(1-k)*pred
    for i in range(n-2,-1,-1):m[i]+=p[i]/(p[i]+q)*(m[i+1]-m[i])
    return _finish(x,m,process_var=q,noise_var=r)

def shoulder_hermite_declip(x, start, end, level=.3):
    """Explicit plateau, cubic Hermite shoulder extrapolation with clipping bound."""
    x=_audio(x);s=_int(start,4,len(x)-5);e=_int(end,s+2,min(s+64,len(x)-4));l=_num(level,.05,.9);sign=1 if x[s]>0 else -1;v=x.astype(float)*sign
    if np.max(abs(v[s:e]-l))>2e-6 or max(v[s-1],v[e])>=l or min(v[s-1],v[e])<0:return _copy(x,'ABSTAIN','PLATEAU_GEOMETRY')
    d0=v[s-1]-v[s-2];d1=v[e+1]-v[e]
    if d0<=0 or d1>=0:return _copy(x,'ABSTAIN','SHOULDER_SLOPE')
    h=interpolate.CubicHermiteSpline([s-1,e],[v[s-1],v[e]],[d0,d1]);z=h(np.arange(s,e));
    if np.max(z)>min(1,l*1.5) or np.min(z)<l-2e-3:return _copy(x,'ABSTAIN','UNSUPPORTED_CURVATURE')
    y=x.astype(float).copy();y[s:e]=np.maximum(z,l)*sign;return _finish(x,y,support=[s,e],peak=float(np.max(z)))
