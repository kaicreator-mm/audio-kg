"""F10-M01 bounded RSR-inspired residual-conditioned bleed suppression."""
import hashlib
import numpy as np
from scipy.signal import stft, istft
from scipy.ndimage import uniform_filter1d, maximum_filter1d

FFT=512
HOP=128
SR=48000
FROZEN_SEPARATOR="SYNTHETIC_FIXED_MASK_V1"
EPS=1e-12

def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def _pcm(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 2*FFT<=len(x)<=30*SR or not np.isfinite(x).all() or np.max(abs(x))>1:
        raise ValueError("normalized mono48k float32")
    return x

def analysis(x):
    _,t,z=stft(x.astype(float),fs=SR,window="hann",nperseg=FFT,noverlap=FFT-HOP,boundary="zeros",padded=True)
    return t,z

def synthesis(z,n):
    _,y=istft(z,fs=SR,window="hann",nperseg=FFT,noverlap=FFT-HOP,boundary=True)
    return y[:n]

def frozen_separator(mixture):
    """Mixture-only deterministic synthetic separator; not a learned MSS."""
    x=_pcm(mixture);_,z=analysis(x)
    f=np.arange(FFT//2+1)*SR/FFT
    w=np.select([f<1200,f<1800,f<2400],[.98,.35,.18],default=.28)
    q=(1-w)*np.where((f>=2000)&(f<=2800),.8,.97)
    return synthesis(w[:,None]*z,len(x)).astype(np.float32),synthesis(q[:,None]*z,len(x)).astype(np.float32)

def features(M,T,O):
    t2=abs(T)**2;o2=abs(O)**2
    ratio=t2/(t2+o2+EPS)
    jump=abs(np.diff(ratio,axis=1,prepend=ratio[:,:1]))
    closure=abs(M-T-O)/(abs(M)+1e-7)
    cross=T*np.conj(O)
    cross_s=uniform_filter1d(cross.real,5,axis=1,mode="nearest")+1j*uniform_filter1d(cross.imag,5,axis=1,mode="nearest")
    coh=np.clip(abs(cross_s)**2/(uniform_filter1d(t2,5,axis=1,mode="nearest")*uniform_filter1d(o2,5,axis=1,mode="nearest")+EPS),0,1)
    # Stable target-dominant spectral ridges, with neighboring bins protected.
    ridge=(ratio>=.65)&(jump<.15)&(abs(T)>=maximum_filter1d(abs(T),3,axis=0))&(abs(T)>max(1e-7,.001*abs(M).max()))
    harmonic=maximum_filter1d(ridge.astype(np.uint8),5,axis=0)>0
    activity=(ratio>=.65)&(abs(T)>max(1e-7,.001*abs(M).max()))
    flux=np.maximum(abs(T)-np.roll(abs(T),1,axis=1),0);flux[:,0]=0
    onset=(flux>.5*np.maximum(abs(T),1e-7))&activity
    onset=maximum_filter1d(onset.astype(np.uint8),3,axis=1)>0
    return ratio,jump,closure,coh,harmonic|activity|onset

def repair(mixture,target,other,support,*,requested=False,authorized=False,separator_version=FROZEN_SEPARATOR,route="SPECIALIZED"):
    x,t,o=map(_pcm,(mixture,target,other))
    if not x.shape==t.shape==o.shape:raise ValueError("alignment")
    if type(support) not in (tuple,list) or len(support)!=2 or any(type(i) is not int for i in support):raise ValueError("support")
    a,b=support
    if not FFT<=a<b<=len(x)-FFT or b-a<1024:raise ValueError("support bounds")
    if route not in ("GENERIC","SPECIALIZED","NEUTRALIZED"):raise ValueError("route")
    r={"route":route,"mixture_sha256":digest(x),"target_sha256":digest(t),"other_sha256":digest(o),"separator_version":separator_version,"support":[a,b],"fft":FFT,"hop":HOP}
    def out(y,status,**extra):
        y=np.asarray(y,dtype=np.float32)
        return y,{**r,**extra,"status":status,"output_sha256":digest(y)}
    if requested is not True:return out(t.copy(),"NO_CHANGE")
    if authorized is not True or separator_version!=FROZEN_SEPARATOR:return out(t.copy(),"BLOCKED")
    clock,M=analysis(x);_,T=analysis(t);_,O=analysis(o)
    ratio,jump,closure,coh,protect=features(M,T,O)
    center=np.rint(clock*SR).astype(int)
    local=(center-FFT//2>=a)&(center+FFT//2<=b)
    power=abs(O)**2
    eligible=(ratio<.6)&(abs(O)>max(1e-7,.001*abs(M).max()))&(coh>=.5)&(closure<=.4)&(~protect)&local[None,:]
    delta=np.zeros_like(T);rows=[]
    weight=np.clip((1-ratio)*coh*(1-np.minimum(closure,1))*(1-np.minimum(jump,1)),.05,1.)
    for j in range(16):
        sl=slice(j*16,(j+1)*16 if j<15 else 257)
        sel=eligible[sl]
        n=int(sel.sum())
        if n<8:continue
        p=power[sl][sel];v=T[sl][sel]*np.conj(O[sl][sel])
        w=weight[sl][sel] if route=="SPECIALIZED" else np.ones(n)
        lam=.05+.15*(1-float(w.mean())) if route=="SPECIALIZED" else .05
        reg=lam*float(np.mean(p))*n
        raw=np.sum(w*v)/(np.sum(w*p)+reg+EPS)
        c=raw*min(1.,.6/max(abs(raw),EPS))
        z=c*O[sl]
        z*=np.minimum(1.,.8*abs(T[sl])/np.maximum(abs(z),EPS))
        delta[sl]=np.where(sel,z,0)
        rows.append({"band":j,"count":n,"coefficient":[float(c.real),float(c.imag)],"raw":[float(raw.real),float(raw.imag)],"mean_weight":float(w.mean()),"regularization":float(lam),"weighted_power":float(np.sum(w*p)),"weighted_cross":[float(np.sum(w*v).real),float(np.sum(w*v).imag)],"ridge_penalty":reg,"mean_ratio":float(ratio[sl][sel].mean()),"mean_jump":float(jump[sl][sel].mean()),"mean_closure":float(closure[sl][sel].mean()),"mean_coherence":float(coh[sl][sel].mean())})
    common={"eligible_bins":int(eligible.sum()),"protected_bins":int((protect&local[None,:]).sum()),"eligible_sha256":digest(eligible),"protection_sha256":digest(protect),"descriptors_sha256":[digest(v) for v in (ratio,jump,closure,coh)],"bands":rows,"applied_bins":int(np.count_nonzero(delta)),"delta_sha256":digest(delta),"protected_nonzero_delta":int(np.count_nonzero(delta[protect])),"outside_frame_nonzero_delta":int(np.count_nonzero(delta[:,~local])),"max_relative_subtraction":float(np.max(abs(delta)/np.maximum(abs(T),EPS)))}
    if not rows or not np.any(delta):return out(t.copy(),"ABSTAIN_NO_SUPPORT",**common)
    correction=synthesis(delta,len(x))
    fade=np.ones(b-a);fade[:256]=np.linspace(0,1,256);fade[-256:]=np.linspace(1,0,256)
    y=t.copy();y[a:b]=(t[a:b].astype(float)-correction[a:b]*fade).astype(np.float32)
    if not np.isfinite(y).all() or np.max(abs(y))>1:return out(t.copy(),"ABSTAIN_OUTPUT_GUARD",**common)
    return out(y,"REPAIRED" if not np.array_equal(y,t) else "NO_CHANGE",**common)

