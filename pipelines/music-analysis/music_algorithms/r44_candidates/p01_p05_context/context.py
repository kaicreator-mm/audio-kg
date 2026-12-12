"""Offline bounded research primitives; no source rights or execution admission."""
from dataclasses import dataclass
import numpy as np
from scipy import signal, stats
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:raise ValueError('normalized mono float32 48k .25–10s')
    return x

def _num(x,lo,hi):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,float,np.integer,np.floating)) or not np.isfinite(x) or not lo<=x<=hi:raise ValueError('parameter bounds')
    return float(x)

def _copy(x,status,reason,**d):return Result(x.copy(),status,reason,d)
def _finish(x,y,**d):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE',**d)
    return Result(y.astype(np.float32),'RENDERED','OK',d)

def pitch_drift(x, frames, f0, confidence, min_conf=.8):
    """Robust Theil–Sen log-pitch slope from explicit observations, not a waveform estimator."""
    x=_audio(x);min_conf=_num(min_conf,.5,1); t=np.asarray(frames);f=np.asarray(f0,dtype=float);c=np.asarray(confidence,dtype=float)
    if t.ndim!=1 or not np.issubdtype(t.dtype,np.integer) or not 8<=len(t)<=512 or f.shape!=t.shape or c.shape!=t.shape or not np.isfinite(f).all() or not np.isfinite(c).all() or np.any(f<0) or np.any((c<0)|(c>1)) or t[0]<0 or t[-1]>=len(x) or np.any(np.diff(t)<=0):raise ValueError('track geometry')
    keep=(c>=min_conf)&(f>=60)&(f<=1000)
    if keep.sum()<8 or np.ptp(t[keep])<.25*SR:return _copy(x,'ABSTAIN','INSUFFICIENT_TRACK')
    a=t[keep]/SR;b=1200*np.log2(f[keep]/440);s,i,lo,hi=stats.theilslopes(b,a,method='joint');err=b-(s*a+i);mad=float(np.median(np.abs(err-np.median(err))))
    if mad>35:return _copy(x,'ABSTAIN','NONLINEAR_TRACK',mad_cents=mad)
    return _copy(x,'OBSERVED','EXPLICIT_TRACK_ONLY',slope_cents_per_second=float(s),interval=[float(lo),float(hi)],mad_cents=mad,used=int(keep.sum()))

def _dtw(a,b,band,penalty):
    """Banded squared-distance DTW; fixed tie order diagonal, up, left."""
    n,m=len(a),len(b); costs=np.full((n+1,m+1),np.inf);prev=np.zeros((n+1,m+1),np.uint8);costs[0,0]=0
    for i in range(1,n+1):
        center=1+(i-1)*(m-1)/(n-1); l=max(1,int(np.ceil(center-band)));r=min(m,int(np.floor(center+band)))
        local=np.sum((b[l-1:r]-a[i-1])**2,axis=1)
        for j,d in zip(range(l,r+1),local):
            vals=(costs[i-1,j-1],costs[i-1,j]+penalty,costs[i,j-1]+penalty);k=0 if vals[0]<=vals[1] and vals[0]<=vals[2] else (1 if vals[1]<=vals[2] else 2);costs[i,j]=d+vals[k];prev[i,j]=k
    if not np.isfinite(costs[n,m]):return None,float('inf')
    i,j=n,m; path=[]
    while i and j:
        path.append((i-1,j-1));k=prev[i,j];i-=k!=2;j-=k!=1
    if i or j:return None,float('inf')
    return path[::-1],float(costs[n,m])

def envelope_dtw(x, source_features, reference_features, band=12, penalty=.01, max_mean_cost=.15):
    """Caller feature tracks; output is index path, never a rendered time warp."""
    x=_audio(x);a=np.asarray(source_features,dtype=float);b=np.asarray(reference_features,dtype=float);penalty=_num(penalty,0,1);max_mean_cost=_num(max_mean_cost,.001,1)
    if a.ndim!=2 or b.ndim!=2 or not 8<=len(a)<=256 or not 8<=len(b)<=256 or a.shape[1]!=b.shape[1] or not 1<=a.shape[1]<=8 or not np.isfinite(a).all() or not np.isfinite(b).all() or np.max(np.abs(a))>1 or np.max(np.abs(b))>1 or type(band) is not int or not 1<=band<=64:raise ValueError('feature geometry')
    if min(np.max(np.std(a,axis=0)),np.max(np.std(b,axis=0)))<.02:return _copy(x,'ABSTAIN','LOW_FEATURE_VARIATION')
    path,cost=_dtw(a,b,band,penalty)
    if path is None or cost/len(path)>max_mean_cost:return _copy(x,'ABSTAIN','PATH_COST')
    return _copy(x,'OBSERVED','FEATURE_PATH_ONLY',path=path,mean_cost=cost/len(path))

def gain_automation(x, frames, gain_db):
    """Explicit piecewise linear dB envelope, constant extension, no implicit normalization."""
    x=_audio(x);f=np.asarray(frames);g=np.asarray(gain_db,dtype=float)
    if f.ndim!=1 or not np.issubdtype(f.dtype,np.integer) or not 2<=len(f)<=128 or g.shape!=f.shape or not np.isfinite(g).all() or np.any((g< -24)|(g>6)) or f[0]<0 or f[-1]>=len(x) or np.any(np.diff(f)<=0):raise ValueError('automation geometry')
    if np.all(g==0):return _copy(x,'IDENTITY','ZERO_GAIN')
    y=x.astype(float)*10**(np.interp(np.arange(len(x)),f,g)/20)
    return _finish(x,y,knots=f.tolist(),gain_db=g.tolist())

def donor_gap(x, start, stop, donor_start, context=256):
    """Explicit non-overlapping donor with affine flank fit; no automatic donor selection."""
    x=_audio(x)
    if any(type(k) is not int for k in (start,stop,donor_start,context)) or not 64<=context<=1024 or not 1<=stop-start<=2048:raise ValueError('span')
    n=stop-start;d=donor_start
    if min(start,d)<context or max(stop,d+n)+context>len(x) or not (d+n+context<=start-context or stop+context<=d-context):raise ValueError('donor support')
    a=np.r_[x[start-context:start],x[stop:stop+context]].astype(float);b=np.r_[x[d-context:d],x[d+n:d+n+context]].astype(float)
    if min(np.std(a),np.std(b))<.005:return _copy(x,'ABSTAIN','LOW_FLANK_ENERGY')
    beta=float(np.dot(a-a.mean(),b-b.mean())/np.dot(b-b.mean(),b-b.mean()));offset=float(a.mean()-beta*b.mean());err=float(np.sqrt(np.mean((a-(beta*b+offset))**2))/np.std(a))
    if not .5<=beta<=2 or abs(offset)>.1 or err>.12:return _copy(x,'ABSTAIN','FLANK_MISMATCH',relative_error=err)
    y=x.copy();v=beta*x[d:d+n].astype(float)+offset
    if np.max(np.abs(v))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE')
    y[start:stop]=v.astype(np.float32);return Result(y,'RENDERED','OK',dict(span=[start,stop],donor=[d,d+n],relative_error=err))

def _noise_profile(power,quantile):
    return np.quantile(power,quantile,axis=1)

def quantile_denoise(x, quantile=.2, max_cut_db=12., strength=1.):
    """Within-source lower spectral quantile, assumes intermittent target and stationary noise."""
    x=_audio(x);quantile=_num(quantile,.1,.3);max_cut_db=_num(max_cut_db,0,18);strength=_num(strength,0,2)
    if max_cut_db==0 or strength==0:return _copy(x,'IDENTITY','ZERO_CONTROL')
    _,_,z=signal.stft(x.astype(float),fs=SR,nperseg=1024,noverlap=768,boundary='zeros',padded=True);p=np.abs(z)**2
    if p.max()<1e-12:return _copy(x,'ABSTAIN','LOW_ENERGY')
    q=_noise_profile(p[:,2:-2],quantile);g=np.sqrt(np.clip(1-strength*q[:,None]/np.maximum(p,1e-20),10**(-max_cut_db/10),1));_,y=signal.istft(z*g,fs=SR,nperseg=1024,noverlap=768,boundary=True)
    return _finish(x,y[:len(x)],estimated_noise_power=float(q.sum()),min_gain=float(g.min()))
