"""Bounded, offline source-free mixing and creative processing.
Inputs are explicit aligned PCM or caller-supplied observations, not inferred stems.
No automatic real-audio admission, source separation, natural quality or standards claim.
"""
from dataclasses import dataclass
import numpy as np
from scipy import signal, optimize, ndimage
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _pcm(x,nd=None):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim not in (1,2) or (x.ndim==2 and x.shape[1]!=2) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1 or (nd is not None and x.ndim!=nd):raise ValueError('finite normalized float32 PCM, 48k, bounded geometry')
    return x

def _num(x,lo,hi):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,float,np.integer,np.floating)) or not np.isfinite(x) or not lo<=x<=hi:raise ValueError('finite numeric bounds')
    return float(x)

def _int(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:raise ValueError('integer bounds')
    return x

def _array(x,nd,lo,hi):
    a=np.asarray(x)
    if a.ndim!=nd or a.dtype.kind not in 'fiu' or not np.isfinite(a).all() or np.any(a<lo) or np.any(a>hi):raise ValueError('array bounds')
    return a.astype(float)

def _refuse(x,why,**d):return Result(x.copy(),'ABSTAIN',why,d)
def _render(x,y,**d):
    if len(y)!=len(x) or y.ndim not in (1,2) or (y.ndim==2 and y.shape[1]!=2) or not np.isfinite(y).all() or np.max(abs(y))>1:return _refuse(x,'OUTPUT_RANGE',**d)
    return Result(y.astype(np.float32),'RENDERED','OK',d)
def _obs(x,**d):return Result(x.copy(),'OBSERVED','OK',d)
def _pair(x,y,nd=None):
    x=_pcm(x,nd);y=_pcm(y,nd)
    if x.shape!=y.shape:raise ValueError('unaligned PCM')
    return x,y

def mix_gain_fit(stems,target,split=.6,max_gain=2.):
    """Joint bounded least squares on training samples; independent held-out check."""
    target=_pcm(target,1);g=_num(max_gain,.1,4);s=_num(split,.3,.8)
    if not isinstance(stems,(tuple,list)) or not 2<=len(stems)<=8:raise ValueError('2–8 aligned stems')
    X=np.column_stack([_pair(target,a,1)[1] for a in stems]).astype(float);v=target.astype(float);k=int(s*len(v));A=X[:k];b=v[:k]
    if np.linalg.matrix_rank(A)<X.shape[1] or np.linalg.cond(A)>1e4:return _refuse(stems[0],'UNIDENTIFIABLE_STEMS')
    fit=optimize.lsq_linear(A,b,bounds=(0,g));y=X@fit.x;base=X[k:]@np.ones(X.shape[1]);e=np.linalg.norm(v[k:]-y[k:]);e0=np.linalg.norm(v[k:]-base)
    if not fit.success or np.linalg.norm(v[k:])<1e-8 or e>=.99*e0 or e>.1*np.linalg.norm(v[k:]):return _refuse(stems[0],'HELDOUT_MISMATCH',error=float(e),baseline=float(e0))
    return _render(stems[0],y,gains=fit.x.tolist(),holdout_rmse=float(e/np.sqrt(len(v)-k)))

def _peak_scale(a,b,ceiling):
    # Feasible nonnegative scalar on the background with fixed foreground.
    z=np.full(a.shape,np.inf);p=b>1e-15;n=b< -1e-15;z[p]=(ceiling-a[p])/b[p];z[n]=(-ceiling-a[n])/b[n]
    return float(np.clip(np.min(z),0,1))
def _peak_mix_loop(a,v,c,k):
    y=a.copy();gs=[]
    for i in range(0,len(a),k):
        j=min(i+k,len(a));g=_peak_scale(a[i:j],v[i:j],c);y[i:j]+=g*v[i:j];gs.append(g)
    return y,np.array(gs)

def _peak_mix_vector(a,v,c,k):
    # Bounded vectorized complete blocks + exact scalar tail. No padding changes constraints.
    n=len(a)//k*k;y=a.copy();gs=[]
    if n:
        A=a[:n].reshape(-1,k*(1 if a.ndim==1 else a.shape[1]));B=v[:n].reshape(A.shape)
        q=np.full(A.shape,np.inf);p=B>1e-15;z=B< -1e-15
        np.divide(c-A,B,out=q,where=p);np.divide(-c-A,B,out=q,where=z)
        g=np.clip(q.min(axis=1),0,1);y[:n]=(A+g[:,None]*B).reshape(a[:n].shape);gs.extend(g)
    if n<len(a):
        g=_peak_scale(a[n:],v[n:],c);y[n:]=a[n:]+g*v[n:];gs.append(g)
    return y,np.array(gs)

def priority_peak_mix(foreground,background,ceiling=.8,block=960):
    """Per-block analytic intersection of feasible peak constraints; fixed lead."""
    x,b=_pair(foreground,background);c=_num(ceiling,.1,.99);k=_int(block,120,4800);a=x.astype(float);v=b.astype(float)
    if np.max(abs(a))>c:return _refuse(x,'FOREGROUND_EXCEEDS_CEILING')
    y,gs=_peak_mix_vector(a,v,c,k)
    return _render(x,y,gains=gs.tolist(),ceiling=c,scope='sample peak only; block gain discontinuities possible')

def priority_energy_mix(foreground,background,rms_limit=.15,block=2400):
    """Solve quadratic mixed-power inequality including source cross term."""
    x,b=_pair(foreground,background);c=_num(rms_limit,.01,.8);k=_int(block,120,9600);a=x.astype(float);v=b.astype(float);y=a.copy();gs=[]
    for i in range(0,len(x),k):
        j=min(i+k,len(x));p=a[i:j];q=v[i:j];A=float(np.mean(q*q));B=float(np.mean(p*q));C=float(np.mean(p*p)-c*c)
        if C>1e-12:return _refuse(x,'FOREGROUND_EXCEEDS_ENERGY')
        g=1. if A<1e-20 else float(np.clip((-B+np.sqrt(max(0,B*B-A*C)))/A,0,1));y[i:j]+=g*q;gs.append(g)
    return _render(x,y,gains=gs,rms_limit=c,scope='block RMS, not peak')

def spectral_carve(x,key,ratio=1.,max_cut_db=12.,frame=1024):
    """Explicit key-driven time-frequency masking; intentional mix EQ, not separation."""
    x,key=_pair(x,key,1);r=_num(ratio,.1,4);cut=_num(max_cut_db,1,24);n=_int(frame,256,2048)
    if n not in (256,512,1024,2048):raise ValueError('frame grid')
    _,_,X=signal.stft(x.astype(float),fs=SR,nperseg=n,noverlap=3*n//4);_,_,K=signal.stft(key.astype(float),fs=SR,nperseg=n,noverlap=3*n//4)
    if np.max(abs(K))<1e-9:return _refuse(x,'SILENT_KEY')
    power=abs(X)**2;kp=abs(K)**2;g=np.clip(np.sqrt(power/(power+r*kp+1e-20)),10**(-cut/20),1);_,y=signal.istft(X*g,fs=SR,nperseg=n,noverlap=3*n//4)
    return _render(x,y[:len(x)],minimum_gain=float(g.min()),alignment='centered STFT')

def stereo_correlation_guard(x,target=.4,block=2400):
    """Bound side power relative to mid per block; correlation surrogate, not exact Pearson for arbitrary M/S covariance."""
    x=_pcm(x,2);t=_num(target,0,.95);k=_int(block,120,9600);v=x.astype(float);m=v.mean(axis=1);s=(v[:,0]-v[:,1])/2;y=np.empty_like(v);gs=[]
    for i in range(0,len(x),k):
        j=min(i+k,len(x));a=m[i:j];b=s[i:j];P=np.mean(a*a);Q=np.mean(b*b)
        if P<1e-12 and Q>1e-8:return _refuse(x,'SIDE_ONLY_BLOCK')
        g=min(1.,np.sqrt(P*(1-t)/((1+t)*max(Q,1e-30))));y[i:j]=np.c_[a+g*b,a-g*b];gs.append(float(g))
    return _render(x,y,gains=gs,target_mid_side_power_ratio=t,scope='uncentered normalized cross-power lower bound; side-only block refuses')

def itd_ild_pan(x,pan=.5,max_delay=24,ild_db=9.):
    """Explicit interaural integer-delay and level cue; not HRTF or speaker simulation."""
    x=_pcm(x,1);p=_num(pan,-1,1);d=_int(max_delay,1,48);a=_num(ild_db,0,18);v=x.astype(float);delay=int(round(abs(p)*d));far=10**(-a*abs(p)/20);z=np.r_[np.zeros(delay),v[:len(v)-delay]]*far if delay else v*far
    y=np.c_[z,v] if p>=0 else np.c_[v,z]
    return _render(x,y,far_delay=delay,far_gain=far,tail='cropped')

def band_pan(x,cutoff=1200.,low_pan=-.5,high_pan=.5):
    """Complementary zero-phase FIR bands to independent equal-power positions."""
    x=_pcm(x,1);f=_num(cutoff,150,8000);p=_num(low_pan,-1,1);q=_num(high_pan,-1,1);v=x.astype(float);lo=signal.fftconvolve(v,signal.firwin(257,f,fs=SR),mode='same');hi=v-lo
    def pan(a):return np.array([np.cos((a+1)*np.pi/4),np.sin((a+1)*np.pi/4)])
    return _render(x,lo[:,None]*pan(p)+hi[:,None]*pan(q),cutoff=f,edge='centered zero extension')

def moving_pan(x,knots,positions):
    """Piecewise-linear pan trajectory followed by equal-power law."""
    x=_pcm(x,1);k=_array(knots,1,0,len(x)-1);p=_array(positions,1,-1,1)
    if not 2<=len(k)<=128 or len(k)!=len(p) or k[0]!=0 or k[-1]!=len(x)-1 or np.any(np.diff(k)<=0) or np.any(k!=np.floor(k)):raise ValueError('ordered full-span frame knots')
    a=(np.interp(np.arange(len(x)),k,p)+1)*np.pi/4;v=x.astype(float)
    return _render(x,np.c_[v*np.cos(a),v*np.sin(a)],scope='explicit creative automation; changes channel geometry')

def principal_mono(x):
    """Dominant uncentered covariance eigenvector downmix; sign anchored, possible content loss."""
    x=_pcm(x,2);v=x.astype(float);w,U=np.linalg.eigh(v.T@v)
    if w[-1]<1e-12 or w[-1]-w[0]<.05*w[-1]:return _refuse(x,'AMBIGUOUS_PRINCIPAL_AXIS')
    a=U[:,-1];a*=1 if a[np.argmax(abs(a))]>=0 else -1;y=v@a/np.sqrt(2)
    return _render(x,y,weights=(a/np.sqrt(2)).tolist(),retained_power_fraction=float(w[-1]/w.sum()))

def covariance_color(x,reference,max_gain=3.):
    """Explicit stereo covariance transport via symmetric square roots; no identity claim."""
    x,ref=_pair(x,reference,2);cap=_num(max_gain,1,4);v=x.astype(float);r=ref.astype(float);C=v.T@v/len(v);R=r.T@r/len(r)
    def power(A,p):
        w,U=np.linalg.eigh(A)
        if w[0]<1e-8 or w[-1]/w[0]>1e4:raise ArithmeticError('ill-conditioned covariance')
        return (U*w**p)@U.T
    try:S=power(C,.5);I=power(C,-.5);T=I@power(S@R@S,.5)@I
    except ArithmeticError:return _refuse(x,'SINGULAR_COVARIANCE')
    if np.linalg.norm(T,2)>cap or np.linalg.svd(T,compute_uv=False)[-1]<1/cap:return _refuse(x,'TRANSPORT_GAIN_BOUND')
    return _render(x,v@T,matrix=T.tolist(),scope='uncentered covariance, not time-aligned identity')

def stereo_matrix_room(x,ir,wet=.3):
    """2x2 MIMO convolution (different channel routing from shared mono IR)."""
    x=_pcm(x,2);h=_array(ir,3,-2,2);w=_num(wet,0,1)
    if h.shape[:2]!=(2,2) or not 2<=h.shape[2]<=24000 or np.max(np.sum(abs(h),axis=(1,2)))>3:raise ValueError('bounded 2x2 output/input IR')
    v=x.astype(float);y=np.column_stack([sum(signal.oaconvolve(v[:,j],h[i,j])[:len(v)] for j in range(2)) for i in range(2)])
    return _render(x,(1-w)*v+w*y,tail='cropped',routing='MIMO output/input')

def channel_vocoder(carrier,modulator,bands=(200,400,800,1600,3200,6400),smooth_ms=20.):
    """Filterbank envelope cross-synthesis with explicit carrier and modulator."""
    x,m=_pair(carrier,modulator,1);f=_array(bands,1,80,12000);ms=_num(smooth_ms,5,100)
    if not 3<=len(f)<=12 or np.any(np.diff(f)<80):raise ValueError('ordered band edges')
    v=x.astype(float);u=m.astype(float);y=np.zeros_like(v);a=np.exp(-1/(ms*SR/1000));used=0
    for lo,hi in zip(f[:-1],f[1:]):
        sos=signal.butter(2,[lo,hi],btype='bandpass',fs=SR,output='sos');c=signal.sosfilt(sos,v);d=signal.sosfilt(sos,u);env=np.sqrt(np.maximum(signal.lfilter([1-a],[1,-a],d*d),0));rms=np.sqrt(np.mean(c*c))
        if rms>1e-4:y+=c*np.minimum(env/rms,3);used+=1
    if used==0 or np.max(abs(m))<1e-6:return _refuse(x,'NO_EXCITATION_OR_MODULATOR')
    return _render(x,y,bands_used=used,scope='creative cross-synthesis; not speech or identity preservation')

def subharmonic_layer(x,f0,amount=.2):
    """Phase-integrated half-frequency oscillator, gated by explicit source envelope."""
    x=_pcm(x,1);f=_array(f0,1,50,1000);w=_num(amount,0,.5)
    if len(f)!=len(x):raise ValueError('per-sample supplied F0')
    v=x.astype(float);p=np.cumsum(np.r_[0.,f[:-1]])*np.pi/SR;env=np.sqrt(ndimage.uniform_filter1d(v*v,size=481,mode='nearest'));y=v+w*np.sqrt(2)*env*np.sin(p)
    return _render(x,y,scope='generated subharmonic from supplied F0; not recovery')

def granular_texture(x,starts,grain=960,hop=480):
    """Explicit reordered Hann grains with weighted overlap-add; creative texture."""
    x=_pcm(x,1);g=_int(grain,240,4800);h=_int(hop,g//4,g);k=_array(starts,1,0,len(x)-g)
    if not 2<=len(k)<=2000 or np.any(k!=np.floor(k)) or (len(k)-1)*h+g>len(x):raise ValueError('bounded grain schedule')
    v=x.astype(float);y=np.zeros_like(v);d=np.zeros_like(v);w=signal.windows.hann(g,sym=False)
    for i,a in enumerate(k.astype(int)):
        j=i*h;y[j:j+g]+=v[a:a+g]*w;d[j:j+g]+=w
    used=d>1e-8;y[used]/=d[used]
    return _render(x,y,covered_frames=int(used.sum()),scope='explicit reordered grains; uncovered samples zero')

def phase_diffuse(x,amount=.5,seed=0):
    """Seeded full-clip spectral phase perturbation; preserves FFT magnitude not timing."""
    x=_pcm(x,1);a=_num(amount,0,1);s=_int(seed,0,2**32-1);X=np.fft.rfft(x.astype(float));p=np.random.default_rng(s).uniform(-np.pi,np.pi,len(X))*a;p[0]=0
    if len(x)%2==0:p[-1]=0
    return _render(x,np.fft.irfft(X*np.exp(1j*p),n=len(x)),scope='nonlocal circular phase effect, not restoration')

def spectral_freeze(x,start,frame=1024):
    """Hold one complex STFT spectrum; synthesize phase-advanced repeated frames."""
    x=_pcm(x,1);n=_int(frame,512,4096)
    if n not in (512,1024,2048,4096):raise ValueError('frame grid')
    s=_int(start,0,len(x)-n);v=x.astype(float);win=signal.windows.hann(n,sym=False);F=np.fft.rfft(v[s:s+n]*win);h=n//4;y=np.zeros(len(v)+n);d=np.zeros_like(y);bins=np.arange(len(F))
    if np.max(abs(F))<1e-8:return _refuse(x,'SILENT_FREEZE_FRAME')
    for i in range(0,len(v),h):
        z=np.fft.irfft(F*np.exp(2j*np.pi*bins*i/n),n);y[i:i+n]+=z*win;d[i:i+n]+=win**2
    # Frozen windowed waveform repeated by bin phase; use bounded OLA scaling,
    # no divide near edge that would amplify a shifted frame.
    y=y[:len(v)]/max(float(np.max(d)),1e-12)
    return _render(x,y,scope='frozen bin-centered spectrum; off-bin coloration and startup fade')

def harmonic_chroma(x,low=80.,high=5000.):
    """FFT peak quadratic interpolation, pitch-class energy from isolated peaks."""
    x=_pcm(x,1);lo=_num(low,50,500);hi=_num(high,lo+100,10000);v=x.astype(float);a=abs(np.fft.rfft(v*signal.windows.hann(len(v),sym=False)));freq=np.fft.rfftfreq(len(v),1/SR);idx=signal.find_peaks(a,height=max(1e-12,a.max()*.035))[0];idx=idx[(freq[idx]>=lo)&(freq[idx]<=hi)&(idx>0)&(idx<len(a)-1)]
    if len(idx)==0:return _refuse(x,'NO_PEAKS')
    l=np.log(np.maximum(a[idx-1],1e-30));c=np.log(np.maximum(a[idx],1e-30));r=np.log(np.maximum(a[idx+1],1e-30));off=np.clip(.5*(l-r)/np.minimum(l-2*c+r,-1e-12),-.5,.5);f=(idx+off)*SR/len(v);pc=np.rint(69+12*np.log2(f/440)).astype(int)%12;p=np.bincount(pc,weights=a[idx]**2,minlength=12);p/=p.sum()
    return _obs(x,chroma=p.tolist(),peaks=len(idx),scope='harmonic peaks may dominate chord root')

def tuning_offset(x,frequencies,weights):
    """Circular weighted mean of supplied pitch residuals modulo semitone."""
    x=_pcm(x);f=_array(frequencies,1,50,5000);w=_array(weights,1,0,1)
    if not 3<=len(f)<=10000 or len(f)!=len(w) or w.sum()<1e-9:raise ValueError('weighted frequency observations')
    z=np.sum(w*np.exp(2j*np.pi*(69+12*np.log2(f/440))))/w.sum()
    if abs(z)<.6:return _refuse(x,'AMBIGUOUS_TUNING')
    return _obs(x,cents=float(np.angle(z)*100/(2*np.pi)),concentration=float(abs(z)),scope='supplied observations; octave/semitone ambiguity')

def chord_template(x,chroma,min_margin=.08):
    """Major/minor triad template cosine match, explicit abstention; not chord truth."""
    x=_pcm(x);c=_array(chroma,1,0,1);m=_num(min_margin,.01,.5)
    if c.shape!=(12,) or np.linalg.norm(c)<1e-10:return _refuse(x,'NO_CHROMA')
    scores=[]
    for root in range(12):
        for quality,third in [('major',4),('minor',3)]:
            t=np.zeros(12);t[[root,(root+third)%12,(root+7)%12]]=1;scores.append((float(c@t/(np.linalg.norm(c)*np.sqrt(3))),root,quality))
    scores.sort(reverse=True);s,r,q=scores[0];margin=s-scores[1][0]
    if margin<m or s<.65:return _refuse(x,'AMBIGUOUS_CHORD',margin=margin)
    return _obs(x,root=r,quality=q,score=s,margin=margin,scope='triad hypothesis only, no temporal/context proof')

def swing_targets(x,beats,onsets,ratio=2/3,max_shift=1200):
    """Assign explicit subdivision events to nearest swing-grid target with bounded edit proposal."""
    x=_pcm(x);b=_array(beats,1,0,len(x)-1);o=_array(onsets,1,0,len(x)-1);r=_num(ratio,.5,.8);s=_int(max_shift,1,4800)
    if not 2<=len(b)<=128 or not 1<=len(o)<=256 or np.any(np.diff(b)<=0) or np.any(np.diff(o)<=0) or np.any(b!=np.floor(b)) or np.any(o!=np.floor(o)):raise ValueError('explicit ordered frame grids')
    grid=np.sort(np.r_[b,b[:-1]+r*np.diff(b)]);idx=np.abs(o[:,None]-grid).argmin(axis=1);t=np.rint(grid[idx]).astype(int)
    if np.any(np.diff(t)<=0) or np.max(abs(t-o))>s:return _refuse(x,'GRID_COLLISION_OR_SHIFT_LIMIT')
    return _obs(x,targets=t.tolist(),deltas=(t-o.astype(int)).tolist(),scope='proposal only; no waveform edit')
