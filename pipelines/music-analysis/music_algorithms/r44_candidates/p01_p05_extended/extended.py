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

def harmonic_product_f0(x, low_hz=80., high_hz=500.):
    """Product of harmonic spectral magnitudes (read-only stationary hypothesis)."""
    x=_audio(x);lo=_num(low_hz,50,150);hi=_num(high_hz,200,800)
    n=min(len(x),48000);v=x[(len(x)-n)//2:(len(x)+n)//2].astype(float);m=np.abs(fft.rfft(v*np.hanning(n),n=4*48000));df=.25
    k=np.arange(int(np.ceil(lo/df)),int(hi/df)+1);parts=np.array([m[k*h] for h in range(1,5)]);p=np.exp(np.mean(np.log(np.maximum(parts,1e-12)),axis=0));i=np.argmax(p)
    if m.max()<1e-4 or np.min(parts[:,i])<.015*m.max():return _copy(x,'ABSTAIN','INSUFFICIENT_HARMONICS')
    return _copy(x,'OBSERVED','HARMONIC_PRODUCT',f0=float(k[i]*df),score=float(p[i]/m.max()))

def partial_phase_frequency(x, nominal_hz=220.):
    """Two-window complex phase increment around a supplied partial frequency."""
    x=_audio(x);f=_num(nominal_hz,80,2000);n=2048;hop=240;s=len(x)//2-n;v=x[s:s+n+hop].astype(float);b=np.hanning(n)*np.exp(-2j*np.pi*f*np.arange(n)/SR);a=b@v[:n];c=b@v[hop:]
    if min(abs(a),abs(c))<1 or abs(abs(a)-abs(c))/abs(a)>.2:return _copy(x,'ABSTAIN','WEAK_OR_UNSTABLE_PARTIAL')
    hz=f+np.angle(c/a*np.exp(-2j*np.pi*f*hop/SR))*SR/(2*np.pi*hop)
    return _copy(x,'OBSERVED','LOCAL_PHASE_INCREMENT',frequency_hz=float(hz))

def epoch_resynthesis(x, source_epochs, target_epochs, radius=240):
    """Explicit pitch-mark grains, nearest time source marks and normalized overlap-add."""
    x=_audio(x);r=_int(radius,120,480);a=np.asarray(source_epochs);b=np.asarray(target_epochs)
    for z in (a,b):
        if z.ndim!=1 or z.dtype.kind not in 'iu' or not 4<=len(z)<=6000 or np.any(z<r) or np.any(z>=len(x)-r) or np.any(z[1:]<=z[:-1]):raise ValueError('epoch geometry')
    a=a.astype(np.int64);b=b.astype(np.int64)
    if any(np.max(np.diff(z))>=2*r or np.min(np.diff(z))<r//3 for z in (a,b)):return _copy(x,'ABSTAIN','UNSUPPORTED_EPOCH_SPACING')
    v=x.astype(float);y=np.zeros(len(x));w=np.zeros(len(x));win=np.hanning(2*r+1);ix=np.searchsorted(a,b);ix=np.clip(ix,1,len(a)-1);ix-= (b-a[ix-1] <= a[ix]-b)
    for s,t in zip(a[ix],b):y[t-r:t+r+1]+=v[s-r:s+r+1]*win;w[t-r:t+r+1]+=win
    valid=w>1e-8;out=v.copy();out[valid]=y[valid]/w[valid];fade=np.minimum(1,w/.5);out=v+fade*(out-v)
    return _finish(x,out,source_marks=len(a),target_marks=len(b))

def lpc_pole_observe(x, order=12):
    """All-pole resonator observations (not phonetic formant truth)."""
    x=_audio(x);p=_int(order,4,24);v=x[:min(len(x),48000)].astype(float);v-=v.mean();v*=np.hanning(len(v));c=np.array([np.dot(v[:len(v)-k],v[k:]) for k in range(p+1)])
    if c[0]<1e-6:return _copy(x,'ABSTAIN','LOW_ENERGY')
    try:a=linalg.solve_toeplitz((c[:-1],c[:-1]),-c[1:])
    except np.linalg.LinAlgError:return _copy(x,'ABSTAIN','SINGULAR_PREDICTOR')
    roots=np.roots(np.r_[1,a]);hz=np.angle(roots)*SR/(2*np.pi);bw=-np.log(np.maximum(abs(roots),1e-12))*SR/np.pi;ok=(hz>150)&(hz<8000)&(bw>0)&(bw<1000);inds=np.argsort(hz[ok]);return _copy(x,'OBSERVED','LPC_POLES',hz=hz[ok][inds].tolist(),bandwidth=bw[ok][inds].tolist())

def erb_band_observe(x):
    """Energy integrated into fixed ERB-spaced spectral bands; read-only."""
    x=_audio(x);f,p=signal.welch(x.astype(float),SR,nperseg=4096,noverlap=2048);edges=(10**(np.linspace(21.4*np.log10(1+.00437*80),21.4*np.log10(1+.00437*16000),25)/21.4)-1)/.00437;k=np.clip(np.searchsorted(edges,f,side='right')-1,0,24);valid=(f>=edges[0])&(f<edges[-1]);power=np.bincount(k[valid],weights=p[valid]*(f[1]-f[0]),minlength=24);return _copy(x,'OBSERVED','ERB_ENERGY',edges=edges.tolist(),power=power.tolist())

def minimum_phase_reference(x, reference, cap_db=6.):
    """Welch log-power ratio smoothed and rendered as a minimum-phase FIR."""
    x=_audio(x);ref=_audio(reference);cap=_num(cap_db,0,9);v=x.astype(float);f,p=signal.welch(v,SR,nperseg=2048);_,q=signal.welch(ref.astype(float),SR,nperseg=2048)
    if min(p.sum(),q.sum())<1e-9:return _copy(x,'ABSTAIN','LOW_ENERGY')
    g=ndimage.gaussian_filter1d(10*np.log10(np.maximum(q,1e-12)/np.maximum(p,1e-12)),8);g=np.clip(g-np.median(g),-cap,cap);h=signal.firwin2(1025,f/(SR/2),10**(g/20));h=signal.minimum_phase(h,half=False);return _finish(x,signal.lfilter(h,[1],v),max_gain_db=float(np.max(abs(g))))

def zero_crossing_splice(x, center, radius=240):
    """Nearest sign transition to explicit proposed edit position; no editing."""
    x=_audio(x);c=_int(center,1,len(x)-2);r=_int(radius,1,1200);s=max(1,c-r);e=min(len(x),c+r+1);k=np.flatnonzero(np.signbit(x[s-1:e-1])!=np.signbit(x[s:e]))+s
    if not len(k):return _copy(x,'ABSTAIN','NO_CROSSING')
    return _copy(x,'OBSERVED','SIGN_TRANSITION',frame=int(k[np.argmin(abs(k-c))]))

def normalized_overlap_lag(x, reference, max_lag=240):
    """Linear overlap-normalized correlation; no circular wrap or waveform edit."""
    x=_audio(x);ref=_audio(reference);d=_int(max_lag,1,2000)
    if len(x)!=len(ref):raise ValueError('clock')
    v=x.astype(float);q=ref.astype(float);n=len(v);lags=np.arange(-d,d+1);cross=signal.correlate(v,q,mode='full',method='fft')[n-1+lags];pv=np.r_[0,np.cumsum(v*v)];pq=np.r_[0,np.cumsum(q*q)];sv=np.maximum(lags,0);sq=np.maximum(-lags,0);length=n-abs(lags);den=np.sqrt((pv[sv+length]-pv[sv])*(pq[sq+length]-pq[sq]));scores=np.divide(cross,den,out=np.zeros_like(cross),where=den>1e-9);i=np.argmax(scores)
    if scores[i]<.5 or np.sum(scores>=scores[i]-.001)>1:return _copy(x,'ABSTAIN','WEAK_OR_AMBIGUOUS_LAG')
    return _copy(x,'OBSERVED','LINEAR_NORMALIZED_LAG',lag=int(lags[i]),score=float(scores[i]))

def fixed_ola_stretch(x, stretch=1.1):
    """Fixed-hop waveform overlap-add baseline without correlation or phase alignment."""
    x=_audio(x);s=_num(stretch,.8,1.25);n=len(x);m=round(n*s);win=np.hanning(960);y=np.zeros(m+1920);w=np.zeros_like(y);v=np.pad(x.astype(float),(480,960));
    for a in range(0,n+480,480):
        b=round(a*s);y[b:b+960]+=v[a:a+960]*win;w[b:b+960]+=win
    start=round(480*s);z=np.divide(y,w,out=np.zeros_like(y),where=w>1e-10)[start:start+m];return _finish(x,z,output_frames=m)

def cubic_fractional_delay(x, delay_frames=.5):
    """Four-point Lagrange fractional delay, explicit zero extension."""
    x=_audio(x);d=_num(delay_frames,-12,12);i=int(np.floor(d));f=d-i;nodes=np.array([-1,0,1,2]);coef=np.array([np.prod([(f-b)/(a-b) for b in nodes if a!=b]) for a in nodes]);v=np.pad(x.astype(float),(16,16));y=sum(c*v[16-i-k:16-i-k+len(x)] for k,c in zip(nodes,coef));return _finish(x,y,delay_frames=d)

def linkwitz_riley_equalize(x, cutoff_hz=1000., low_db=-6., high_db=0.):
    """Fourth-order LR crossover, independent gains; summed phase is not linear."""
    x=_audio(x);f=_num(cutoff_hz,100,8000);lo=_num(low_db,-12,6);hi=_num(high_db,-12,6);v=x.astype(float);l=signal.butter(2,f,fs=SR,output='sos');h=signal.butter(2,f,fs=SR,btype='high',output='sos');a=signal.sosfilt(np.vstack((l,l)),v);b=signal.sosfilt(np.vstack((h,h)),v);return _finish(x,a*10**(lo/20)+b*10**(hi/20))

def multiband_sidechain_duck(x, reference, cutoff_hz=2000., threshold_db=-24., cut_db=6.):
    """Externally keyed high-band duck, complementary centered FIR split."""
    x=_audio(x);ref=_audio(reference);f=_num(cutoff_hz,500,8000);th=_num(threshold_db,-48,-6);cut=_num(cut_db,0,12)
    if len(x)!=len(ref):raise ValueError('clock')
    v=x.astype(float);h=signal.firwin(513,f,fs=SR);low=signal.fftconvolve(v,h,mode='same');block=480;levels=np.sqrt(np.mean(np.pad(ref.astype(float),(0,(-len(x))%block)).reshape(-1,block)**2,axis=1));g=np.interp(np.arange(len(x)),np.arange(len(levels))*block,np.where(levels>=10**(th/20),10**(-cut/20),1));return _finish(x,low+(v-low)*g,min_gain=float(g.min()))

def hold_release_gate(x, threshold_db=-30., cut_db=18., hold_ms=50., release_ms=30.):
    """Block RMS gate with hold counter and causal release in gain, not hysteresis."""
    x=_audio(x);th=_num(threshold_db,-60,-6);cut=_num(cut_db,0,30);hold=round(_num(hold_ms,0,200)/5);rel=_num(release_ms,5,200);v=x.astype(float);block=240;floor=10**(-cut/20);a=np.exp(-block/(SR*rel/1000));rms=np.sqrt(np.mean(np.pad(v,(0,(-len(v))%block)).reshape(-1,block)**2,axis=1));g=[];left=0;prev=1.
    for z in rms:
        if z>=10**(th/20):left=hold;prev=1.
        elif left>0:left-=1
        else:prev=floor+a*(prev-floor)
        g.append(prev)
    return _finish(x,v*np.repeat(g,block)[:len(v)],gain=g)

def rms_lookahead_compress(x, threshold_db=-18., ratio=4., lookahead_ms=10.):
    """Forward RMS detector and static gain; not a sample limiter."""
    x=_audio(x);th=_num(threshold_db,-48,-6);r=_num(ratio,1,12);n=round(_num(lookahead_ms,2,40)*SR/1000);v=x.astype(float);p=np.r_[0,np.cumsum(np.pad(v*v,(0,n-1)))];rms=np.sqrt(np.maximum((p[n:]-p[:-n])/n,0));db=20*np.log10(np.maximum(rms,1e-10));g=10**(-np.maximum(db-th,0)*(1-1/r)/20);return _finish(x,v*g,min_gain=float(g.min()))

def stereo_allpass_decorrelate(x, coefficient=.6):
    """Opposite-sign first-order allpass sections; channel magnitudes preserved in steady state."""
    x=_audio(x,2);a=_num(coefficient,.1,.85);v=x.astype(float);y=np.column_stack([signal.lfilter([a,1],[1,a],v[:,0]),signal.lfilter([-a,1],[1,-a],v[:,1])]);return _finish(x,y)

def frequency_selective_balance(x, cutoff_hz=800., low_right_db=-6., high_left_db=0.):
    """Independent complementary low-right/high-left attenuation; stereo only."""
    x=_audio(x,2);f=_num(cutoff_hz,100,6000);a=_num(low_right_db,-12,0);b=_num(high_left_db,-12,0);v=x.astype(float);h=signal.firwin(513,f,fs=SR);low=signal.fftconvolve(v,h[:,None],mode='same',axes=0);hi=v-low;y=np.column_stack((low[:,0]+hi[:,0]*10**(b/20),hi[:,1]+low[:,1]*10**(a/20)));return _finish(x,y)

def _hampel_scalar(v,r):
    a=np.pad(v,r,mode='edge');return np.array([np.median(a[i:i+2*r+1]) for i in range(len(v))])

def _hampel_median(v,r):return ndimage.median_filter(v,size=2*r+1,mode='nearest')

def hampel_evidence(x, radius=5, sigma=6., floor=.02):
    """Median/MAD local outlier proposals, never automatic repair."""
    x=_audio(x);r=_int(radius,2,15);s=_num(sigma,3,12);f=_num(floor,.005,.2);v=x.astype(float);m=_hampel_median(v,r);err=abs(v-m);mad=_hampel_median(err,r);hits=np.flatnonzero(err>np.maximum(s*1.4826*mad,f));return _copy(x,'OBSERVED','LOCAL_MEDIAN_OUTLIERS',frames=hits.tolist())

def sparse_dct_gap(x, start, end, keep=8, iterations=80):
    """Explicit gap in locally sparse DCT representation, alternating known-sample projection."""
    x=_audio(x);s=_int(start,512,len(x)-513);e=_int(end,s+1,min(s+128,len(x)-512));k=_int(keep,2,32);it=_int(iterations,10,150);v=x[s-512:e+512].astype(float);mask=np.ones(len(v),bool);mask[512:512+e-s]=False;y=v.copy();y[~mask]=0
    for _ in range(it):
        c=fft.dct(y,norm='ortho');idx=np.argpartition(abs(c),-k)[-k:];z=np.zeros_like(c);z[idx]=c[idx];y=fft.idct(z,norm='ortho');y[mask]=v[mask]
    out=x.astype(float);out[s:e]=y[~mask];return _finish(x,out,span=[s,e])

def frequency_median_suppress(x, ratio=6., cut_db=12.):
    """Suppress narrow peaks above neighboring frequency median in centered STFT."""
    x=_audio(x);r=_num(ratio,2,12);cut=_num(cut_db,0,18);v=x.astype(float);_,_,z=signal.stft(v,SR,nperseg=1024,noverlap=768);m=abs(z);base=ndimage.median_filter(m,size=(9,1),mode='nearest');g=np.where(m>r*np.maximum(base,1e-8),10**(-cut/20),1.);_,y=signal.istft(z*g,SR,nperseg=1024,noverlap=768);return _finish(x,y[:len(x)],modified_bins=int(np.sum(g<1)))

def local_polynomial_smooth(x, window=11, order=3):
    """Savitzky–Golay smoothing, explicit low-band signal assumption."""
    x=_audio(x);w=_int(window,5,41);p=_int(order,2,4)
    if w%2==0 or p>=w:raise ValueError('odd window and order')
    return _finish(x,signal.savgol_filter(x.astype(float),w,p,mode='interp'))
