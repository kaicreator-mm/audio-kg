"""Offline production effects, explicit 48 kHz finite clips. Not active ACU.
Reverb/effect targets are creative specifications, never natural restoration.
All tails cropped to input geometry. Quantization returns normalized float PCM.
"""
from dataclasses import dataclass
import numpy as np
from scipy import signal, ndimage, fft
import json, re, shutil, subprocess
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _pcm(x,channels=None):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim not in (1,2) or (x.ndim==2 and x.shape[1]!=2) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:raise ValueError('bounded normalized float32 mono/stereo 48k')
    if channels is not None and x.ndim!=channels:raise ValueError('channel geometry')
    return x

def _n(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi:raise ValueError('numeric bounds')
    return float(v)
def _i(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError('integer bounds')
    return v

def _copy(x,why,**d):return Result(x.copy(),'ABSTAIN',why,d)
def _out(x,y,**d):
    if y.shape!=x.shape or not np.isfinite(y).all() or np.max(abs(y))>1:return _copy(x,'OUTPUT_RANGE',**d)
    return Result(y.astype('f4'),'RENDERED','OK',d)
def _wet(x,z,mix,**d):
    w=_n(mix,0,1);return _out(x,(1-w)*x.astype(float)+w*z,wet=w,tail='CROPPED',**d)
def _delay(x,d):
    y=np.zeros_like(x,dtype=float);y[d:]=x[:-d];return y

def convolution_room(x,ir,wet=.25):
    """Explicit causal IR, overlap-add convolution (no IR acquisition)."""
    x=_pcm(x);h=np.asarray(ir)
    if h.ndim!=1 or h.dtype.kind not in 'fiu' or not 2<=len(h)<=48000 or not np.isfinite(h).all() or np.sum(abs(h))>4:raise ValueError('IR bounds')
    z=signal.oaconvolve(x.astype(float),h.astype(float) if x.ndim==1 else h[:,None],axes=0)[:len(x)]
    return _wet(x,z,wet,ir_frames=len(h))

def schroeder_room(x,decay=.65,wet=.3):
    """Four parallel feedback combs followed by two all-pass diffusers."""
    x=_pcm(x);g=_n(decay,.1,.85);v=x.astype(float);z=np.zeros_like(v)
    for d in (1423,1559,1747,1867):
        a=np.zeros(d+1);a[0]=1;a[-1]=-g
        z+=signal.lfilter([1-g],a,_delay(v,d),axis=0)/4
    for d in (241,83):
        a=np.r_[1.,np.zeros(d-1),-.5];b=np.r_[-.5,np.zeros(d-1),1.]
        z=signal.lfilter(b,a,z,axis=0)
    return _wet(x,z,wet,comb_feedback=g)

def fdn_room(x,decay=.65,wet=.3):
    """Four delay lines with normalized Hadamard scattering, block feedback."""
    x=_pcm(x,1);g=_n(decay,.1,.85);ds=(1423,1559,1747,1867);H=np.array([[1,1,1,1],[1,-1,1,-1],[1,1,-1,-1],[1,-1,-1,1]],float)/2
    states=np.zeros((len(x),4));out=np.zeros(len(x));v=x.astype(float)
    for a in range(0,len(x),min(ds)):
        b=min(len(x),a+min(ds));q=np.zeros((b-a,4))
        for j,d in enumerate(ds):
            lo=max(a,d)
            if lo<b:q[lo-a:,j]=states[lo-d:b-d,j]
        states[a:b]=v[a:b,None]*.5+g*q@H;out[a:b]=q@np.array([.5,-.5,.5,-.5])
    return _wet(x,out,wet,scattering_norm=1.,feedback=g)

def _var_delay(v,delay):
    t=np.arange(len(v))-delay
    return np.interp(t,np.arange(len(v)),v,left=0,right=0)

def chorus(x,base_ms=18.,depth_ms=3.,rate=.7,wet=.35):
    x=_pcm(x,1);b=_n(base_ms,8,35);d=_n(depth_ms,.1,7);r=_n(rate,.1,5)
    t=np.arange(len(x))/SR;v=x.astype(float);z=sum(_var_delay(v,SR/1000*(b+d*np.sin(2*np.pi*r*t+p))) for p in (0,2*np.pi/3,4*np.pi/3))/3
    return _wet(x,z,wet,voices=3)

def flanger(x,base_ms=3.,depth_ms=1.,rate=.7,feedback=.45,wet=.35):
    x=_pcm(x,1);b=_n(base_ms,1,8);d=_n(depth_ms,.1,.9*b);r=_n(rate,.1,5);g=_n(feedback,-.75,.75);w=_n(wet,0,1)
    delays=SR/1000*(b+d*np.sin(2*np.pi*r*np.arange(len(x))/SR));buf=x.astype(float).copy();z=np.zeros(len(x))
    for i,dd in enumerate(delays):
        pos=i-dd;j=int(np.floor(pos));a=pos-j
        z[i]=(1-a)*buf[j]+a*buf[j+1] if j>=0 else (a*buf[0] if j==-1 else 0.)
        buf[i]+=g*z[i]
    return _wet(x,z,w,feedback=g)

def phaser(x,rate=.6,low_hz=250.,high_hz=2200.,wet=.5):
    x=_pcm(x,1);r=_n(rate,.1,5);lo=_n(low_hz,80,1000);hi=_n(high_hz,lo+100,6000);w=_n(wet,0,1);t=np.arange(len(x))/SR
    f=lo*(hi/lo)**(.5+.5*np.sin(2*np.pi*r*t));q=np.tan(np.pi*f/SR);a=(q-1)/(q+1);z=x.astype(float)
    for _ in range(4):
        y=np.empty_like(z);xp=yp=0.
        for i,c in enumerate(a):y[i]=c*z[i]+xp-c*yp;xp=z[i];yp=y[i]
        z=y
    return _wet(x,z,w,stages=4)

def pingpong_delay(x,delay_frames=2400,feedback=.5,wet=.5):
    x=_pcm(x,2);d=_i(delay_frames,480,24000);g=_n(feedback,0,.8);z=np.zeros_like(x,dtype=float);v=x.astype(float)
    for a in range(d,len(x),d):
        b=min(a+d,len(x));z[a:b]=v[a-d:b-d,::-1]+g*z[a-d:b-d,::-1]
    return _wet(x,z,wet,feedback=g)

def ducked_multitap_echo(x,taps,wet=.25,threshold=.05,depth_db=12.,release_frames=960):
    """Input-dependent wet echo ducking, explicit sparse taps and causal dry RMS."""
    x=_pcm(x);z=np.zeros_like(x,dtype=float)
    if not isinstance(taps,(tuple,list)) or not 1<=len(taps)<=12:raise ValueError('tap count')
    total=0.;last=0
    for d,g in taps:
        d=_i(d,last+1,96000);g=_n(g,-1,1);total+=abs(g);last=d;z+=g*_delay(x,d)
    if total>2:raise ValueError('tap L1 bound')
    t=_n(threshold,.001,.5);dep=_n(depth_db,1,24);rel=_i(release_frames,120,4800)
    v=x.astype(float);power=np.mean(v*v,axis=1) if x.ndim==2 else v*v
    # Causal trailing RMS, shared channels; zero startup history, no lookahead.
    c=np.r_[0.,np.cumsum(power)];k=np.arange(1,len(v)+1);rms=np.sqrt(np.maximum(0,(c[k]-c[np.maximum(0,k-rel)])/rel));gain=10**(-dep*np.clip(rms/t,0,1)/20)
    return _wet(x,z*(gain[:,None] if x.ndim==2 else gain),wet,taps=len(taps),minimum_wet_gain=float(gain.min()),detector='CAUSAL_DRY_RMS')

def frequency_shift(x,hz=50.):
    x=_pcm(x,1);h=_n(hz,-1000,1000);z=signal.hilbert(x.astype(float));y=np.real(z*np.exp(2j*np.pi*h*np.arange(len(x))/SR))
    return _out(x,y,shift_hz=h,edge='FINITE_HILBERT',not_pitch=True)

def ring_mod(x,hz=40.,wet=.5):
    x=_pcm(x,1);h=_n(hz,10,2000);z=x.astype(float)*np.cos(2*np.pi*h*np.arange(len(x))/SR)
    return _wet(x,z,wet,carrier_hz=h)

def harmonic_exciter(x,cutoff=3000.,drive=3.,amount=.2):
    """High-pass nonlinear residual, not ordinary full-band saturation."""
    x=_pcm(x,1);f=_n(cutoff,1000,10000);d=_n(drive,1,6);a=_n(amount,0,.5);sos=signal.butter(2,f,fs=SR,btype='highpass',output='sos');v=x.astype(float);h=signal.sosfilt(sos,v)
    # Rectification plus odd nonlinear products, DC rejected by second HP.
    z=signal.sosfilt(sos,np.tanh(d*h)+.25*(d*h)**2-d*h)
    return _out(x,v+a*z,cutoff=f,alias_guard='NONE')

def asymmetric_waveshape(x,drive=2.,asymmetry=.2,wet=.5):
    """Oversampled smooth asymmetric rational clip with DC removal."""
    x=_pcm(x,1);d=_n(drive,1,8);a=_n(asymmetry,0,.8);w=_n(wet,0,1);u=signal.resample_poly(x.astype(float),4,1);v=d*u;z=v/(1+np.abs(v))+a*v*v/(1+v*v);z-=np.mean(z);y=signal.resample_poly(z,1,4)[:len(x)]
    return _wet(x,y,w,oversample=4,dc='GLOBAL_MEAN')

def _peaking(v,f,q,db):
    A=10**(db/40);w=2*np.pi*f/SR;al=np.sin(w)/(2*q);b=[1+al*A,-2*np.cos(w),1-al*A];a=[1+al/A,-2*np.cos(w),1-al/A];return signal.lfilter(b,a,v)

def midside_eq(x,hz=1000.,q=1.,mid_db=0.,side_db=3.):
    x=_pcm(x,2);f=_n(hz,80,16000);q=_n(q,.2,8);m=_n(mid_db,-12,12);s=_n(side_db,-12,12);v=x.astype(float);mid=(v[:,0]+v[:,1])/2;side=(v[:,0]-v[:,1])/2
    a=_peaking(mid,f,q,m);b=_peaking(side,f,q,s);return _out(x,np.c_[a+b,a-b],mid_db=m,side_db=s)

def phase_peak_reduce(x,coefficients=(-.8,-.4,.4,.8)):
    """Pick one causal allpass candidate only if sample peak decreases."""
    x=_pcm(x,1);v=x.astype(float)
    if not isinstance(coefficients,(tuple,list)) or not 1<=len(coefficients)<=16:raise ValueError('candidate count')
    best=v;peak=float(np.max(abs(v)));coef=None
    for c in coefficients:
        a=_n(c,-.95,.95);z=signal.lfilter([a,1],[1,a],v);p=float(np.max(abs(z)))
        if p<peak-1e-7:best=z;peak=p;coef=a
    if coef is None:return Result(x.copy(),'IDENTITY','NO_PEAK_IMPROVEMENT',{'sample_peak':peak})
    return _out(x,best,coefficient=coef,sample_peak=peak,not_truepeak=True)

def resonance_suppress(x,threshold_db=12.,max_cut_db=12.,frame=1024):
    """STFT peak-prominence driven attenuation relative to frequency median."""
    x=_pcm(x,1);t=_n(threshold_db,3,30);c=_n(max_cut_db,1,24);n=_i(frame,512,2048)
    if n not in (512,1024,2048):raise ValueError('FFT sizes')
    _,_,z=signal.stft(x.astype(float),fs=SR,nperseg=n,noverlap=n*3//4);m=20*np.log10(np.maximum(abs(z),1e-10));base=ndimage.median_filter(m,size=(9,1),mode='nearest');g=10**(-np.minimum(c,np.maximum(0,m-base-t))/20);_,y=signal.istft(z*g,fs=SR,nperseg=n,noverlap=n*3//4)
    return _out(x,y[:len(x)],min_gain=float(g.min()),alignment='CENTERED_STFT')

def _quant(v,step):return np.round(v/step)*step

def tpdf_dither(x,bits=16,seed=0):
    x=_pcm(x);b=_i(bits,8,24);s=_i(seed,0,2**32-1);step=2.**(1-b);rng=np.random.default_rng(s);v=x.astype(float);y=_quant(v+step*(rng.random(v.shape)-rng.random(v.shape)),step)
    if np.max(y)>1-step or np.min(y)<-1:return _copy(x,"SIGNED_GRID_OVERFLOW")
    return _out(x,y,bits=b,seed=s,final_stage=True)

def shaped_dither(x,bits=16,seed=0,feedback=.8):
    """First-order error feedback, TPDF dither, explicit zero initial state."""
    x=_pcm(x);b=_i(bits,8,24);s=_i(seed,0,2**32-1);a=_n(feedback,.1,.95);step=2.**(1-b);rng=np.random.default_rng(s);v=x.astype(float);noise=step*(rng.random(v.shape)-rng.random(v.shape));y=np.empty_like(v);e=0.
    for i in range(len(v)):
        u=v[i]-a*e+noise[i];y[i]=_quant(u,step);e=y[i]-(v[i]-a*e)
    if np.max(y)>1-step or np.min(y)<-1:return _copy(x,"SIGNED_GRID_OVERFLOW")
    return _out(x,y,bits=b,seed=s,error_feedback=a,final_stage=True)

FFMPEG_VERSION='ffmpeg version 7.1.5-0+deb13u1 '
def loudnorm_two_pass(x,target=-18.,peak=-2.,lra=7.):
    """Actual FFmpeg loudnorm analysis/render, reject non-linear fallback.
    Version pin and raw geometry checked; not a standards certification.
    """
    x=_pcm(x);t=_n(target,-30,-12);p=_n(peak,-9,-1);r=_n(lra,1,15);exe=shutil.which('ffmpeg')
    if not exe:return _copy(x,'FFMPEG_MISSING')
    channels=1 if x.ndim==1 else 2;raw=x.astype('<f4',copy=False).tobytes()
    try:
        ver=subprocess.run([exe,'-version'],capture_output=True,check=True,timeout=5).stdout.decode().splitlines()[0]
        if not ver.startswith(FFMPEG_VERSION):return _copy(x,'FFMPEG_VERSION',version=ver)
        prefix=[exe,'-hide_banner','-nostdin','-threads','1','-filter_threads','1','-f','f32le','-ar',str(SR),'-ac',str(channels),'-i','pipe:0','-af'];f=f'loudnorm=I={t}:TP={p}:LRA={r}:print_format=json'
        def run(f):
            a=subprocess.run(prefix+[f,'-f','f32le','-ar',str(SR),'-ac',str(channels),'pipe:1'],input=raw,capture_output=True,timeout=30,check=True);m=re.findall(r'\{[^{}]*"input_i"[^{}]*\}',a.stderr.decode());return a.stdout,json.loads(m[-1])
        _,a=run(f);keys=['input_i','input_tp','input_lra','input_thresh','target_offset'];vals={k:float(a[k]) for k in keys}
        if not all(np.isfinite(list(vals.values()))):return _copy(x,'UNMEASURABLE_LOUDNESS')
        f+=f':measured_I={vals["input_i"]}:measured_TP={vals["input_tp"]}:measured_LRA={vals["input_lra"]}:measured_thresh={vals["input_thresh"]}:offset={vals["target_offset"]}:linear=true'
        data,b=run(f)
        if b.get('normalization_type')!='linear':return _copy(x,'DYNAMIC_FALLBACK',analysis=a,render=b)
        measured_i,measured_tp=float(b['output_i']),float(b['output_tp'])
        if not np.isfinite([measured_i,measured_tp]).all() or abs(measured_i-t)>.2 or measured_tp>p+.02:return _copy(x,'TARGET_UNMET',analysis=a,render=b)
        if len(data)!=len(raw):return _copy(x,'GEOMETRY',raw_bytes=len(data))
        y=np.frombuffer(data,dtype='<f4').reshape(x.shape)
        return _out(x,y,version=ver,analysis=a,render=b,alignment='UNVERIFIED')
    except (OSError,subprocess.SubprocessError,ValueError,KeyError,IndexError):return _copy(x,'FFMPEG_EXECUTION')

def spectral_transient_shape(x,amount=.5,frame=1024):
    """Broadband gain controlled by positive spectral flux, not RMS envelope."""
    x=_pcm(x,1);a=_n(amount,-.8,1.);n=_i(frame,512,2048)
    if n not in (512,1024,2048):raise ValueError('FFT sizes')
    _,_,z=signal.stft(x.astype(float),fs=SR,nperseg=n,noverlap=n*3//4);m=abs(z);flux=np.sum(np.maximum(0,np.diff(m,axis=1,prepend=m[:,:1])),axis=0)/np.maximum(np.sum(m,axis=0),1e-12);g=1+a*np.clip(flux,0,1);_,y=signal.istft(z*g,fs=SR,nperseg=n,noverlap=n*3//4)
    return _out(x,y[:len(x)],gain_min=float(g.min()),gain_max=float(g.max()),alignment='CENTERED_STFT')

def oversampled_domain_limit(x,ceiling=.7,lookahead=120,release=480):
    """4x-domain linked gain before decimation, separate 8x final check.
    Finite-grid bound only; refuses if decimation creates overshoot.
    """
    x=_pcm(x);cap=_n(ceiling,.25,.95);la=_i(lookahead,12,960);rel=_i(release,24,2400)
    inp=float(np.max(abs(signal.resample_poly(x.astype(float),8,1,axis=0,window=('kaiser',9.)))))
    if inp<=cap:return Result(x.copy(),"IDENTITY","BELOW_FINAL_GRID",{"grid_peak":inp,"min_gain":1.,"finite_grid":8})
    v=signal.resample_poly(x.astype(float),4,1,axis=0);p=np.max(abs(v),axis=1) if v.ndim==2 else abs(v)
    # centered conservative dilation spans both past and future; explicit offline lookahead.
    demand=np.minimum(1.,.96*cap/np.maximum(ndimage.maximum_filter1d(p,size=2*la*4+1,mode='nearest'),1e-12));g=np.empty(len(v));state=1.;alpha=np.exp(-1/(rel*4))
    for i,t in enumerate(demand):state=min(t,1-(1-state)*alpha);g[i]=state
    y=signal.resample_poly(v*(g[:,None] if v.ndim==2 else g),1,4,axis=0)[:len(x)];q=signal.resample_poly(y,8,1,axis=0,window=('kaiser',9.));peak=float(np.max(abs(q)))
    if peak>cap:return _copy(x,'FINAL_GRID_GUARD',grid_peak=peak)
    return _out(x,y,grid_peak=peak,min_gain=float(g.min()),finite_grid=8)
