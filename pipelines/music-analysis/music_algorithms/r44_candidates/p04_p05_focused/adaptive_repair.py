"""Bounded adaptive processing and repair. Explicit hypotheses, no natural truth or dispatch.
PCM float32 48k, mono except stereo glitch observation. No implicit clipping.
"""
from dataclasses import dataclass
import numpy as np
from scipy import signal, ndimage, linalg, optimize, interpolate, fft, stats
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _pcm(x,stereo=False):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or (x.ndim!=2 or x.shape[1]!=2 if stereo else x.ndim!=1) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:raise ValueError('bounded float32 PCM')
    return x

def _n(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi:raise ValueError('numeric bound')
    return float(v)
def _i(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError('integer bound')
    return v

def _v(v,lo,hi,m=1,M=10000):
    a=np.asarray(v)
    if a.ndim!=1 or a.dtype.kind not in 'fiu' or not m<=len(a)<=M or not np.isfinite(a).all() or np.any((a<lo)|(a>hi)):raise ValueError('vector bounds')
    return a.astype(float)
def _span(x,a,b,limit=96000):
    _i(a,0,len(x)-1);_i(b,a+1,len(x));_i(b-a,1,limit);return a,b

def _mask(x,spans):
    if not isinstance(spans,(tuple,list)) or not 1<=len(spans)<=128:raise ValueError('spans')
    m=np.zeros(len(x),bool);last=0
    for a,b in spans:
        _span(x,a,b,480000)
        if a<last:raise ValueError('overlap/order')
        m[a:b]=True;last=b
    return m

def _copy(x,status,reason,**d):return Result(x.copy(),status,reason,d)
def _out(x,y,**d):
    if x.shape!=y.shape or not np.isfinite(y).all() or np.max(abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE')
    return Result(y.astype('f4'),'RENDERED','OK',d)
def _rms(a):return float(np.sqrt(np.mean(np.asarray(a,dtype=float)**2)))
def _err(a,b):return _rms(np.asarray(a,float)-b)
def _replace(x,a,b,v,**d):
    y=x.astype(float);y[a:b]=v;return _out(x,y,**d)
def _context(x,a,b,c):
    _span(x,a,b);_i(c,8,4096)
    if a<c or b+c>len(x):raise ValueError('insufficient context')
    return x[a-c:b+c].astype(float),np.r_[np.arange(c),np.arange(c+b-a,2*c+b-a)]

def rail_asymmetry(x,positive=.8,negative=-.8,tolerance=.0001,min_run=3):
    """Separate polarity-specific plateau runs, not proof of clipping."""
    x=_pcm(x);p=_n(positive,.05,1);n=_n(negative,-1,-.05);t=_n(tolerance,0,.01);r=_i(min_run,2,128)
    def runs(mask):
        edges=np.flatnonzero(np.diff(np.r_[False,mask,False]));return [[int(a),int(b)] for a,b in zip(edges[::2],edges[1::2]) if b-a>=r]
    return _copy(x,'OBSERVED','RAIL_HYPOTHESES',positive=runs(abs(x-p)<=t),negative=runs(abs(x-n)<=t))

def stereo_glitch_coincidence(x,threshold=.15,radius=2):
    """Coincident second-difference spikes, distinguishes one-channel candidates."""
    x=_pcm(x,True);t=_n(threshold,.01,1);r=_i(radius,0,16);v=abs(np.diff(x.astype(float),n=2,axis=0));m=v>t
    shared=m[:,0]&ndimage.maximum_filter1d(m[:,1],2*r+1,mode='constant');other=m[:,1]&ndimage.maximum_filter1d(m[:,0],2*r+1,mode='constant')
    return _copy(x,'OBSERVED','COINCIDENCE_NOT_CAUSE',shared=(np.flatnonzero(shared)+1).tolist(),left_only=(np.flatnonzero(m[:,0]&~shared)+1).tolist(),right_only=(np.flatnonzero(m[:,1]&~other)+1).tolist())

def bandlimited_gap(x,start,end,context=256,cutoff=2000.,iterations=80):
    """Alternating bandlimit and known-sample constraints on a local finite FFT grid."""
    x=_pcm(x);a,b=_span(x,start,end,512);v,known=_context(x,a,b,context);c=context;fc=_n(cutoff,100,12000);it=_i(iterations,1,300);mask=fft.rfftfreq(len(v),1/SR)<=fc
    y=v.copy();y[c:c+b-a]=0
    for _ in range(it):
        y=fft.irfft(fft.rfft(y)*mask,len(y));y[known]=v[known]
    residual=_rms(fft.irfft(fft.rfft(y)*~mask,len(y)))
    if residual>.15*max(_rms(v[known]),1e-8):return _copy(x,'ABSTAIN','BAND_MODEL_MISMATCH',residual=residual)
    return _replace(x,a,b,y[c:c+b-a],residual=residual,iterations=it)

def harmonic_am_gap(x,start,end,f0=300.,harmonics=3,context=256):
    """Fit linearly evolving quadratures on both shoulders and predict the gap."""
    x=_pcm(x);a,b=_span(x,start,end,512);v,k=_context(x,a,b,context);f=_n(f0,70,1500);h=_i(harmonics,1,8);u=np.linspace(-1,1,len(v));phase=2*np.pi*f*np.arange(len(v))/SR;z=phase[:,None]*np.arange(1,h+1);q=np.c_[np.cos(z),np.sin(z)];q=np.c_[q,q*u[:,None]]
    mat=q[k];coef,_,rank,s=np.linalg.lstsq(mat,v[k],rcond=1e-7)
    if rank!=q.shape[1] or s[-1]<1e-5*s[0] or _err(mat@coef,v[k])>.12*max(_rms(v[k]),1e-8):return _copy(x,'ABSTAIN','HARMONIC_AM_MISMATCH')
    return _replace(x,a,b,(q@coef)[context:context+b-a],fit=_err(mat@coef,v[k]))

def stft_phase_bridge(x,start,end,frame=256):
    """Bridge short gaps with complex endpoint-frame phasors and expected phase advance."""
    x=_pcm(x);a,b=_span(x,start,end,512);n=_i(frame,128,1024)
    if a<n or b+n>len(x):raise ValueError('shoulder bounds')
    l=fft.rfft(x[a-n:a].astype(float))/n;r=fft.rfft(x[b:b+n].astype(float))/n;f=2*np.pi*np.arange(len(l))/n
    r=r*np.exp(-1j*f*(b-a+n));phase=np.angle(r*np.conj(l));u=(np.arange(b-a)+1)/(b-a+1);amp=(1-u[:,None])*abs(l)+u[:,None]*abs(r)
    z=amp*np.exp(1j*(np.angle(l)+phase*u[:,None]+(np.arange(b-a)+n)[:,None]*f));w=np.full(len(l),2.);w[0]=1
    if n%2==0:w[-1]=1
    if _rms(x[a-n:a])<1e-6 or _rms(x[b:b+n])<1e-6:return _copy(x,'ABSTAIN','LOW_ENERGY')
    return _replace(x,a,b,z.real@w,model='FFT_BIN_PHASE_BRIDGE')

def template_click_remove(x,start,template,cap=1.):
    """Remove known transient shape after local linear-baseline nuisance fit."""
    x=_pcm(x);q=_v(template,-1,1,8,512);a,b=_span(x,start,start+len(q),512);c=_n(cap,.01,2);u=np.linspace(-1,1,len(q));A=np.c_[np.ones(len(q)),u,q];v=x[a:b].astype(float);coef,_,rank,_=np.linalg.lstsq(A,v,rcond=1e-8)
    if rank<3 or abs(coef[-1])>c or abs(coef[-1])<1e-5:return _copy(x,'ABSTAIN','TEMPLATE_FIT')
    return _replace(x,a,b,v-coef[-1]*q,coefficient=float(coef[-1]))

def robust_baseline(x,calibration,degree=2,delta=.005):
    """Huber IRLS drift model using explicit target-free calibration spans."""
    x=_pcm(x);m=_mask(x,calibration);d=_i(degree,1,3);h=_n(delta,.00001,.1);t=np.linspace(-1,1,len(x));A=np.polynomial.legendre.legvander(t,d);B=A[m];v=x[m].astype(float)
    if len(v)<32 or np.ptp(t[m])<1.5 or np.linalg.cond(B)>100:return _copy(x,'ABSTAIN','CALIBRATION_GEOMETRY')
    c=np.linalg.lstsq(B,v,rcond=None)[0]
    for _ in range(12):
        w=np.sqrt(np.minimum(1,h/np.maximum(abs(v-B@c),1e-12)));c=np.linalg.lstsq(B*w[:,None],v*w,rcond=None)[0]
    drift=A@c
    if np.max(abs(drift))>.25:return _copy(x,'ABSTAIN','BASELINE_CAP')
    return _out(x,x.astype(float)-drift,coefficients=c.tolist())

def tracked_narrowband(x,frequency_knots,bandwidth=15.):
    """Demodulate a known moving interferer, low-pass complex envelope, subtract."""
    x=_pcm(x);f=_v(frequency_knots,30,2000,2,128);bw=_n(bandwidth,3,60);hz=np.interp(np.arange(len(x)),np.linspace(0,len(x)-1,len(f)),f);ph=2*np.pi*np.r_[0.,np.cumsum(hz[:-1])]/SR;osc=np.exp(1j*ph);sos=signal.butter(3,bw,fs=SR,output='sos');env=signal.sosfiltfilt(sos,x.astype(float)*osc.conj());return _out(x,x.astype(float)-2*(env*osc).real,bandwidth=bw,edge='FILTfilt')

def sure_dct_denoise(x,sigma=.02,block=512):
    """Block orthonormal DCT soft shrink with SURE threshold, known Gaussian sigma."""
    x=_pcm(x);s=_n(sigma,.0001,.2);n=_i(block,128,2048);y=x.astype(float).copy();thresholds=[]
    for a in range(0,len(x),n):
        z=fft.dct(y[a:a+n],norm='ortho');v=np.sort(abs(z));k=np.arange(1,len(z)+1);risk=len(z)*s*s+np.cumsum(v*v)+(len(z)-k)*v*v-2*s*s*k;th=min(float(v[np.argmin(risk)]),s*np.sqrt(2*np.log(len(z))));thresholds.append(th);y[a:a+n]=fft.idct(np.sign(z)*np.maximum(abs(z)-th,0),norm='ortho')
    return _out(x,y,threshold_min=min(thresholds),threshold_max=max(thresholds))

def inverse_softclip(x,drive=2.,ceiling=.8,max_input=.9):
    """Invert explicitly known y=ceiling*tanh(drive*x); refuse saturated observations."""
    x=_pcm(x);d=_n(drive,.2,8);c=_n(ceiling,.1,1);m=_n(max_input,.1,1);ratio=x.astype(float)/c
    if np.max(abs(ratio))>=.98:return _copy(x,'ABSTAIN','INVERSE_UNSTABLE')
    y=np.arctanh(ratio)/d
    if np.max(abs(y))>m:return _copy(x,'ABSTAIN','INVERSE_CAP')
    return _out(x,y)

def peak_constrained_level(x,target_db=-20.,peak=.8,max_gain_db=12.):
    """Uniform gain toward target RMS subject to sample ceiling and gain cap."""
    x=_pcm(x);t=10**(_n(target_db,-60,-3)/20);p=_n(peak,.05,1);c=10**(_n(max_gain_db,0,24)/20);r=_rms(x)
    if r<1e-8:return _copy(x,'ABSTAIN','SILENCE')
    g=min(t/r,p/np.max(abs(x)),c);return _out(x,x.astype(float)*g,gain=float(g),achieved_rms=r*g,target_feasible=bool(abs(r*g-t)<1e-9))

def _smooth_fit(v,w,lam):
    n=len(v);diag=w+2*lam;diag=diag.copy();diag[[0,-1]]-=lam;ab=np.zeros((3,n));ab[1]=diag;ab[0,1:]=-lam;ab[2,:-1]=-lam
    return linalg.solve_banded((1,1),ab,w*v)

def smooth_gain_fit(x,desired_db,confidence,smoothness=5.,cap_db=9.):
    """Weighted quadratic gain trajectory fitting with first-difference regularization."""
    x=_pcm(x);v=_v(desired_db,-24,24,2,1000);w=_v(confidence,0,1,len(v),len(v));lam=_n(smoothness,.01,100);cap=_n(cap_db,.1,24)
    if w.sum()<1e-6:return _copy(x,'ABSTAIN','NO_CONFIDENCE')
    g=np.clip(_smooth_fit(v,w,lam),-cap,cap);g=np.interp(np.arange(len(x)),np.linspace(0,len(x)-1,len(g)),g);return _out(x,x.astype(float)*10**(g/20),gain_db_min=float(g.min()),gain_db_max=float(g.max()))

def calibrated_transfer(x,input_levels,output_levels):
    """Monotone PCHIP magnitude transfer calibrated on explicit level pairs; preserve sign."""
    x=_pcm(x);u=_v(input_levels,0,1,3,64);v=_v(output_levels,0,1,len(u),len(u))
    if u[0]!=0 or v[0]!=0 or np.any(np.diff(u)<=0) or np.any(np.diff(v)<0):raise ValueError('monotonic calibration')
    if np.max(abs(x))>u[-1]:return _copy(x,'ABSTAIN','OUTSIDE_CALIBRATION')
    return _out(x,np.sign(x)*interpolate.PchipInterpolator(u,v)(abs(x)))

def _peaking(f,q,g):
    A=10**(g/40);w=2*np.pi*f/SR;a=np.sin(w)/(2*q);c=np.cos(w);return np.array([1+a*A,-2*c,1-a*A]),np.array([1+a/A,-2*c,1-a/A])
def fit_peaking_eq(x,frequency,desired_db,validation_frequency,validation_db):
    """Fit bounded single parametric bell to measured magnitude, independent heldout frequencies."""
    x=_pcm(x);f=_v(frequency,30,18000,5,64);t=_v(desired_db,-12,12,len(f),len(f));vf=_v(validation_frequency,30,18000,3,64);vt=_v(validation_db,-12,12,len(vf),len(vf))
    if len(set(f)&set(vf)) or len(np.unique(f))!=len(f) or len(np.unique(vf))!=len(vf):raise ValueError('independent frequencies')
    def response(p,h):
        b,a=_peaking(np.exp(p[0]),np.exp(p[1]),p[2]);return 20*np.log10(np.maximum(abs(signal.freqz(b,a,worN=h,fs=SR)[1]),1e-12))
    fit=optimize.least_squares(lambda p:response(p,f)-t,[np.log(np.clip(f[np.argmax(abs(t))],40,16000)),0.,float(t[np.argmax(abs(t))])],bounds=([np.log(40),np.log(.2),-12],[np.log(16000),np.log(10),12]),max_nfev=100)
    p=fit.x
    err=_err(response(p,vf),vt)
    if not fit.success or _err(response(p,f),t)>.5*max(_rms(t),.05) or _rms(vt)<.05 or err>.5*_rms(vt):return _copy(x,'ABSTAIN','HELDOUT_RESPONSE',rmse=err)
    b,a=_peaking(np.exp(p[0]),np.exp(p[1]),p[2]);return _out(x,signal.lfilter(b,a,x.astype(float)),frequency=float(np.exp(p[0])),q=float(np.exp(p[1])),gain_db=float(p[2]),heldout_rmse=err)

def calibrated_gate_threshold(x,noise_db,wanted_db,margin_db=2.):
    """Infer separated gate threshold from labeled level calibration, not classify audio."""
    x=_pcm(x);n=_v(noise_db,-120,0,5,2000);v=_v(wanted_db,-120,0,5,2000);m=_n(margin_db,0,12);lo=float(np.quantile(n,.95))+m;hi=float(np.quantile(v,.05))-m
    if lo>=hi:return _copy(x,'ABSTAIN','CALIBRATION_OVERLAP',noise_bound=lo,wanted_bound=hi)
    return _copy(x,'OBSERVED','CALIBRATION_ONLY',threshold_db=(lo+hi)/2,noise_bound=lo,wanted_bound=hi)

def attack_time_fit(x,step_times_ms,gain,initial=1.,final=.5):
    """Infer one-pole time constant from supplied step response samples."""
    x=_pcm(x);t=_v(step_times_ms,.01,2000,4,200);g=_v(gain,0,2,len(t),len(t));a=_n(initial,0,2);b=_n(final,0,2)
    if abs(a-b)<.01:raise ValueError('nontrivial step')
    u=(g-b)/(a-b)
    if np.any((u<=0)|(u>=1)) or np.any(np.diff(t)<=0):return _copy(x,'ABSTAIN','NONEXPONENTIAL_RESPONSE')
    k=-np.dot(t,np.log(u))/np.dot(t,t);err=_err(np.exp(-k*t),u)
    if k<=0 or err>.04:return _copy(x,'ABSTAIN','NONEXPONENTIAL_RESPONSE',rmse=err)
    return _copy(x,'OBSERVED','SUPPLIED_STEP_ONLY',tau_ms=float(1/k),rmse=err)

def validated_mix(x,alternative,reference,calibration,validation):
    """Fit convex dry/alternative blend on calibration and require heldout benefit."""
    x=_pcm(x);a=_pcm(alternative);r=_pcm(reference)
    if a.shape!=x.shape or r.shape!=x.shape:raise ValueError('matched geometry')
    c=_mask(x,calibration);v=_mask(x,validation)
    if np.any(c&v) or c.sum()<64 or v.sum()<64:raise ValueError('disjoint calibration')
    d=a.astype(float)-x;target=r.astype(float)-x;den=np.dot(d[c],d[c]);w=float(np.clip(np.dot(d[c],target[c])/max(den,1e-20),0,1));y=x.astype(float)+w*d;base=_err(x[v],r[v]);err=_err(y[v],r[v])
    if w<1e-6 or base<1e-7 or err>.9*base:return _copy(x,'ABSTAIN','NO_HELDOUT_BENEFIT',weight=w,heldout=err,baseline=base)
    return _out(x,y,weight=w,heldout=err,baseline=base)

def protected_level(x,protected,target_db=-20.,peak=.95,max_gain_db=12.):
    """Solve gain on unprotected samples to meet whole-wave RMS subject to ceiling."""
    x=_pcm(x);m=_mask(x,protected);t=10**(_n(target_db,-60,-3)/20);p=_n(peak,.05,1);cap=10**(_n(max_gain_db,0,24)/20);z=x.astype(float);power=t*t*len(z)-np.dot(z[m],z[m]);e=np.dot(z[~m],z[~m])
    if e<1e-15 or power<0 or np.max(abs(z[m]))>p:return _copy(x,'ABSTAIN','PROTECTED_TARGET_INFEASIBLE')
    g=min(np.sqrt(power/e),cap,p/max(np.max(abs(z[~m])),1e-10));y=z.copy();y[~m]*=g;return _out(x,y,gain=float(g),achieved_rms=_rms(y),target_feasible=bool(abs(_rms(y)-t)<1e-8))

def quantile_dynamics_match(x,reference,block=480,cap_db=6.):
    """Map block RMS distribution to reference quantiles (unpaired, no temporal matching)."""
    x=_pcm(x);r=_pcm(reference);n=_i(block,120,2048);cap=_n(cap_db,.1,12)
    def blocks(z):return np.array([_rms(z[a:a+n]) for a in range(0,len(z),n)])
    a=blocks(x);b=blocks(r)
    if np.min(a)<1e-5 or np.ptp(a)<1e-5 or np.min(b)<1e-5:return _copy(x,'ABSTAIN','DEGENERATE_DISTRIBUTION')
    ranks=stats.rankdata(a,method='average');p=(ranks-.5)/len(a);g=np.clip(20*np.log10(np.quantile(b,p)/a),-cap,cap);y=x.astype(float)*np.repeat(10**(g/20),n)[:len(x)];return _out(x,y,block_gain_db=g.tolist())

def compressor_curve_fit(x,input_db,output_db):
    """Fit static hard-knee threshold/ratio to calibrated dB pairs; advisory only."""
    x=_pcm(x);u=_v(input_db,-90,0,6,200);v=_v(output_db,-90,0,len(u),len(u))
    def model(p):return u-np.maximum(u-p[0],0)*(1-1/p[1])
    fit=optimize.least_squares(lambda p:model(p)-v,[-24.,3.],bounds=([-60,1.01],[-3,20]),max_nfev=100);p=fit.x;err=_err(model(p),v)
    if not fit.success or err>.5 or np.sum(u<p[0])<2 or np.sum(u>p[0])<2:return _copy(x,'ABSTAIN','CURVE_NOT_IDENTIFIABLE',rmse=err)
    return _copy(x,'OBSERVED','SUPPLIED_STATIC_CURVE',threshold_db=float(p[0]),ratio=float(p[1]),rmse=err)
