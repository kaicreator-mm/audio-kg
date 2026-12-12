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

def _external(x, filters, target=None):
    """Fixed, numeric-only filter construction by public functions; no caller filter strings."""
    target=len(x) if target is None else target
    exe=shutil.which('ffmpeg')
    if exe is None:return _copy(x,'ABSTAIN','FFMPEG_MISSING')
    try:
        ver=subprocess.run([exe,'-version'],capture_output=True,timeout=5,check=True).stdout.decode().splitlines()[0]
        if not ver.startswith(FFMPEG_VERSION+' '):return _copy(x,'ABSTAIN','FFMPEG_VERSION',version=ver)
        cmd=[exe,'-hide_banner','-loglevel','error','-nostdin','-threads','1','-filter_threads','1','-f','f32le','-ar',str(SR),'-ac','1','-i','pipe:0','-af',filters,'-f','f32le','-ar',str(SR),'-ac','1','pipe:1']
        raw=subprocess.run(cmd,input=x.astype('<f4',copy=False).tobytes(),capture_output=True,timeout=30,check=True).stdout
    except (OSError,subprocess.SubprocessError,IndexError):return _copy(x,'ABSTAIN','FFMPEG_EXECUTION')
    if len(raw)%4:return _copy(x,'ABSTAIN','MALFORMED_PCM')
    y=np.frombuffer(raw,dtype='<f4');delta=target-len(y)
    if not len(y) or abs(delta)>4096:return _copy(x,'ABSTAIN','DURATION_MISMATCH',raw_frames=len(y),target=target)
    y=np.pad(y,(0,max(delta,0)))[:target]
    return _finish(x,y,version=ver,filter=filters,raw_frames=len(raw)//4,tail_adjustment=delta,alignment='UNVERIFIED')

def rubberband_pitch(x,cents=100.):
    """Actual Rubber Band via pinned FFmpeg, formant option not validated as preserved."""
    x=_audio(x);c=_num(cents,-300,300)
    return _external(x,f'rubberband=pitch={2**(c/1200):.12f}:tempo=1:formant=preserved:pitchq=quality')

def rubberband_tempo(x,ratio=1.15):
    x=_audio(x);r=_num(ratio,.8,1.25)
    return _external(x,f'rubberband=tempo={r:.12f}:pitch=1:transients=crisp',round(len(x)/r))

def fft_noise_reduce(x,floor_db=-40.,reduction_db=12.):
    x=_audio(x);f=_num(floor_db,-65,-25);r=_num(reduction_db,3,24)
    return _external(x,f'afftdn=nf={f}:nr={r}:tn=0')

def wavelet_noise_reduce(x,sigma=.035,percent=85.):
    x=_audio(x);s=_num(sigma,.001,.12);p=_num(percent,20,100)
    return _external(x,f'afwtdn=sigma={s}:percent={p}:levels=5:wavet=sym4:samples=2048:adaptive=0')

def nonlocal_noise_reduce(x,strength=.01):
    x=_audio(x);s=_num(strength,.0001,.1)
    return _external(x,f'anlmdn=s={s}:p=0.001:r=0.003')

def ffmpeg_declick(x,threshold=2.):
    x=_audio(x);t=_num(threshold,1,10)
    return _external(x,f'adeclick=w=40:o=75:a=2:t={t}:b=2')

def ffmpeg_declip(x,threshold=10.):
    x=_audio(x);t=_num(threshold,4,20)
    return _external(x,f'adeclip=w=40:o=75:a=8:t={t}:n=1000')

def ffmpeg_sample_limit(x,ceiling_db=-6.):
    x=_audio(x);c=_num(ceiling_db,-12,-1)
    return _external(x,f'alimiter=limit={10**(c/20):.12f}:attack=5:release=60:level=0:latency=1')

def ffmpeg_deess(x,intensity=.7,maximum=.5,frequency=.5):
    x=_audio(x);i=_num(intensity,.1,1);m=_num(maximum,.1,.9);f=_num(frequency,.2,.8)
    return _external(x,f'deesser=i={i}:m={m}:f={f}')

def ffmpeg_tilt(x,frequency=1500.,gain_db=-6.):
    x=_audio(x);f=_num(frequency,300,6000);g=_num(gain_db,-9,9)
    return _external(x,f'tiltshelf=f={f}:g={g}:t=q:w=0.5:p=2')

def pole_bandwidth(x,frequency=900.,bandwidth=180.,ratio=1.5):
    """Replace one explicitly supplied resonator denominator, preserving its residual."""
    x=_audio(x);f=_num(frequency,300,3500);b=_num(bandwidth,80,500);r=_num(ratio,.6,1.8)
    def denominator(bw):
        rho=np.exp(-np.pi*bw/SR);return [1,-2*rho*np.cos(2*np.pi*f/SR),rho*rho]
    residual=signal.lfilter(denominator(b),[1],x.astype(float));y=signal.lfilter([1],denominator(b*r),residual)
    return _finish(x,y,old_bandwidth=b,new_bandwidth=b*r)

def spectral_flatness(x):
    x=_audio(x);f,p=signal.welch(x.astype(float),SR,nperseg=2048)
    p=p[1:];m=float(p.mean())
    if m<1e-13:return _copy(x,'ABSTAIN','LOW_ENERGY')
    v=float(np.exp(np.mean(np.log(np.maximum(p,m*1e-12))))/m)
    return _copy(x,'OBSERVED','SPECTRAL_FLATNESS',flatness=v)

def subband_contrast(x):
    x=_audio(x);f,p=signal.welch(x.astype(float),SR,nperseg=4096)
    if p.sum()<1e-10:return _copy(x,'ABSTAIN','LOW_ENERGY')
    edges=(250,500,1000,2000,4000,8000,16000);values=[]
    for lo,hi in zip(edges,edges[1:]):
        a=p[(f>=lo)&(f<hi)];q=np.quantile(a,[.2,.8]);values.append(float(10*np.log10((q[1]+1e-16)/(q[0]+1e-16))))
    return _copy(x,'OBSERVED','SUBBAND_CONTRAST',edges=edges,contrast_db=values)

def beat_path(x,novelty,period=50):
    """Explicit caller novelty at 100 Hz; bounded dynamic-programming beat proposals."""
    x=_audio(x);p=_int(period,30,100);a=np.asarray(novelty,dtype=float)
    if a.ndim!=1 or len(a)!=len(x)//480 or not np.isfinite(a).all() or np.min(a)<0:raise ValueError('novelty geometry')
    if np.ptp(a)<1e-8:return _copy(x,'ABSTAIN','NO_NOVELTY')
    a=a/max(a.max(),1e-12);n=len(a);score=np.full(n,-np.inf);prev=np.full(n,-1,dtype=int);lo=round(.8*p);hi=round(1.2*p)
    for j in range(n):
        if j<p:score[j]=a[j]-.35
        k=np.arange(max(0,j-hi),j-lo+1)
        if len(k):
            val=score[k]+a[j]-.35-2*((j-k-p)/p)**2;idx=int(np.argmax(val))
            if val[idx]>score[j]:score[j]=val[idx];prev[j]=k[idx]
    j=int(np.argmax(score));path=[]
    while j>=0:path.append(j);j=int(prev[j])
    return _copy(x,'OBSERVED','BEAT_PROPOSALS',frames=[480*k for k in path[::-1]],score=float(np.max(score)))

def _window_spectra(x,n=1024,h=240):
    frames=np.lib.stride_tricks.sliding_window_view(x,n)[::h];window=np.hanning(n);out=np.empty((len(frames),n//2+1),dtype=float)
    for j in range(0,len(frames),64):out[j:j+64]=abs(fft.rfft(frames[j:j+64]*window,axis=1))
    return out

def whitened_flux(x,threshold=.18):
    x=_audio(x);thr=_num(threshold,.05,.8);n=1024;h=240
    z=_window_spectra(x,n,h);floor=ndimage.maximum_filter1d(z,size=21,axis=0,origin=10,mode='nearest');v=z/np.maximum(floor,1e-4)
    scores=np.mean(np.maximum(v[1:]-v[:-1],0),axis=1);peaks=signal.find_peaks(scores,height=thr,distance=5)[0]
    return _copy(x,'OBSERVED','WHITENED_FLUX',frames=((peaks+1)*h+n//2).tolist(),scores=scores[peaks].tolist())

def stereo_rotate(x,degrees=15.):
    x=_audio(x,2);a=np.deg2rad(_num(degrees,-30,30));c=np.cos(a);s=np.sin(a);y=x.astype(float)@np.array([[c,s],[-s,c]])
    return _finish(x,y,degrees=float(np.rad2deg(a)))

def interpolated_peak(x,factor=8):
    x=_audio(x);k=_int(factor,4,16)
    if k not in (4,8,16):raise ValueError('factor')
    y=signal.resample_poly(x.astype(float),k,1,window=('kaiser',8.6));return _copy(x,'OBSERVED','FINITE_GRID_PEAK',sample_peak=float(np.max(abs(x))),grid_peak=float(np.max(abs(y))),factor=k)

def band_expander(x,crossover=3500.,threshold_db=-35.,ratio=2.):
    x=_audio(x);f=_num(crossover,1000,6000);t=_num(threshold_db,-55,-20);r=_num(ratio,1.2,3)
    lo=signal.sosfilt(signal.butter(2,f,fs=SR,output='sos'),x.astype(float));hi=x-lo
    rms=np.sqrt(ndimage.uniform_filter1d(hi*hi,1200,mode='nearest').clip(0)+1e-16);db=20*np.log10(rms);g=10**(np.maximum(-18,np.minimum(0,(db-t)*(r-1)))/20)
    return _finish(x,lo+hi*g,min_gain=float(g.min()),max_gain=float(g.max()))

def reference_coherence(x,reference):
    x=_audio(x);ref=_audio(reference)
    if len(x)!=len(ref):raise ValueError('same clock length')
    if np.std(x)<1e-6 or np.std(ref)<1e-6:return _copy(x,'ABSTAIN','LOW_ENERGY')
    f,c=signal.coherence(x.astype(float),ref.astype(float),SR,nperseg=1024);_,p=signal.welch(ref.astype(float),SR,nperseg=1024)
    bands=[]
    for a,b in [(0,500),(500,2000),(2000,8000),(8000,16000)]:
        mask=(f>=a)&(f<b);w=p[mask];bands.append(None if w.sum()<1e-12 else float(np.dot(c[mask],w)/w.sum()))
    return _copy(x,'OBSERVED','REFERENCE_COHERENCE',coherence=bands)

def pchip_gap(x,start,end):
    x=_audio(x);s=_int(start,4,len(x)-5);e=_int(end,s+1,min(s+32,len(x)-4));idx=np.r_[s-4:s,e:e+4];v=x[idx].astype(float)
    y=x.astype(float);y[s:e]=interpolate.PchipInterpolator(idx,v)(np.arange(s,e))
    return _finish(x,y,start=s,end=e)
