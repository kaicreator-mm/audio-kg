"""Known synthetic mask harmonic continuation, not autonomous defect repair."""
import numpy as np
from scipy.signal import find_peaks
from scipy.optimize import least_squares
from r49_spectral_repair_probe import fixtures, sha, rmse


def harmonic_candidate(x, span, protected, source_pin, *, known_synthetic=False):
    def hold(reason):
        return x.copy(),reason
    if known_synthetic is not True:return hold('SCOPE')
    if sha(x)!=source_pin:return hold('PIN')
    if not isinstance(span,tuple) or len(span)!=2 or not all(type(k) is int for k in span):return hold('SPAN')
    a,b=span; sr=48000; context=4096
    if not context<=a<b<=len(x)-context or b-a>8192:return hold('SPAN')
    if any(max(a,l)<min(b,r) for l,r in protected):return hold('PROTECTED')
    # Fit on left clean context, independently verify the right context.
    tl=np.arange(-context,0)/sr; tr=np.arange(b-a,b-a+context)/sr
    left=x[a-context:a].astype(float); right=x[b:b+context].astype(float)
    level=max(rmse(left),rmse(right))
    if level<.001:return hold('LOW_ENERGY')
    nfft=32768; spec=np.abs(np.fft.rfft(left*np.hanning(context),nfft))
    peaks,_=find_peaks(spec); peaks=peaks[(peaks>10)&(peaks<nfft//2)]
    if len(peaks)<2:return hold('PEAKS')
    peaks=sorted(peaks,key=lambda i:spec[i],reverse=True)[:2]
    f0=np.array(peaks)*sr/nfft
    def design(t,f):return np.column_stack([g(2*np.pi*h*t) for h in f for g in (np.cos,np.sin)])
    c0=np.linalg.lstsq(design(tl,f0),left,rcond=None)[0]
    def residual(v):return design(tl,v[:2])@v[2:]-left
    fit=least_squares(residual,np.r_[f0,c0],bounds=(np.r_[f0-10,[-2]*4],np.r_[f0+10,[2]*4]),max_nfev=30)
    if not fit.success:return hold('FIT')
    f=fit.x[:2];c=fit.x[2:]; el=rmse(residual(fit.x)); er=rmse(design(tr,f)@c-right)
    if max(el,er)>.02*level:return hold('NONSTATIONARY_WITNESS')
    p=design(np.arange(b-a)/sr,f)@c
    if not np.isfinite(p).all() or np.max(np.abs(p))>1:return hold('RANGE')
    if rmse(p-x[a:b])<max(1e-5,5*max(el,er)):return hold('NO_CHANGE')
    y=x.copy();y[a:b]=p.astype(np.float32)
    assert y[:a].tobytes()==x[:a].tobytes() and y[b:].tobytes()==x[b:].tobytes()
    return y,'CANDIDATE'


def run():
    rows=[];neg=[]
    for ctx,kind,n,x,clean,rect,span in fixtures():
        pin=sha(x); y,status=harmonic_candidate(x,span,[],pin,known_synthetic=True)
        assert sha(x)==pin
        a,b=span; assert y[:a].tobytes()==x[:a].tobytes() and y[b:].tobytes()==x[b:].tobytes()
        if status!='CANDIDATE':assert sha(y)==pin
        ratio=rmse(y[a:b]-clean[a:b])/rmse(x[a:b]-clean[a:b]);rows.append((status,ratio));print(ctx,kind,n,status,ratio)
        if kind=='dropout':
            y,status=harmonic_candidate(clean,span,[],sha(clean),known_synthetic=True);neg.append(status);print('WRONG_MASK',ctx,n,status,rmse(y-clean))
    print('TOTAL',len(rows),'candidate',sum(s=='CANDIDATE' for s,r in rows),'improved',sum(r<1-1e-6 for s,r in rows),'worse',sum(r>1+1e-6 for s,r in rows),'best',min(r for s,r in rows),'worst_accepted',max(r for s,r in rows if s=='CANDIDATE'),'wrong_mask_edits',sum(s=='CANDIDATE' for s in neg),'wrong_mask_n',len(neg))
    _,_,_,x,_,_,span=next(fixtures());p=sha(x)
    for sp,pr,pin,syn,want in [(span,[span],p,True,'PROTECTED'),(span,[],'bad',True,'PIN'),(span,[],p,False,'SCOPE'),((1,2),[],p,True,'SPAN')]:
        y,status=harmonic_candidate(x,sp,pr,pin,known_synthetic=syn);assert status==want and sha(y)==p;print('GUARD',status)

if __name__=='__main__':run()
