"""Synthetic known-mask harmonic continuation; no real-media authority."""
import hashlib
import numpy as np
from scipy.optimize import least_squares

SR=48000

def rmse(x): return float(np.sqrt(np.mean(np.asarray(x,dtype=float)**2)))
def digest(x): return hashlib.sha256(x.tobytes()).hexdigest()

def candidate(x, span, dynamic, *, known_synthetic=False, protected=()):
    def hold(reason): return x.copy(),reason
    if known_synthetic is not True: return hold('SCOPE')
    a,b=span; c=2400
    if not c<=a<b<=len(x)-c or b-a>2400: return hold('SPAN')
    if any(max(a,l)<min(b,r) for l,r in protected): return hold('PROTECTED')
    left=x[a-c:a].astype(float);right=x[b:b+c].astype(float)
    tl=np.arange(-c,0)/SR; tr=np.arange(b-a,b-a+c)/SR
    # Model time is centered at the left context midpoint for conditioning.
    tl+=c/(2*SR);tr+=c/(2*SR)
    scale=max(rmse(left),rmse(right))
    if scale<.001:return hold('ENERGY')
    spec=abs(np.fft.rfft(left*np.hanning(c),65536));freqs=np.fft.rfftfreq(65536,1/SR)
    ids=np.flatnonzero((freqs>=100)&(freqs<=350));f0=freqs[ids[np.argmax(spec[ids])]]
    def design(t,p):
        f=p[0];s=p[1] if dynamic else 0.;phase=2*np.pi*(f*t+.5*s*t*t)
        v=np.column_stack([g(k*phase) for k in range(1,5) for g in (np.cos,np.sin)])
        return np.column_stack((v,v*t[:,None]/.05)) if dynamic else v
    def coefficients(p):return np.linalg.lstsq(design(tl,p),left,rcond=None)[0]
    def err(p):return design(tl,p)@coefficients(p)-left
    init=[f0,0.] if dynamic else [f0];bounds=([f0-15,-1000],[f0+15,1000]) if dynamic else ([f0-15],[f0+15])
    fit=least_squares(err,init,bounds=bounds,max_nfev=30,x_scale='jac')
    if not fit.success:return hold('FIT')
    coef=coefficients(fit.x); el=rmse(err(fit.x));er=rmse(design(tr,fit.x)@coef-right)
    if max(el,er)>.02*scale:return hold('WITNESS')
    p=design(np.arange(b-a)/SR+c/(2*SR),fit.x)@coef
    if not np.isfinite(p).all() or max(abs(p))>1:return hold('RANGE')
    if rmse(p-x[a:b])<max(1e-5,5*max(el,er)):return hold('NO_CHANGE')
    y=x.copy();y[a:b]=p.astype(np.float32)
    return y,'CANDIDATE'

def fixtures():
    t=np.arange(24000)/SR-.25;rng=np.random.default_rng(4871)
    for name,slope,am,noise in [('stationary',0,0,0),('slow_chirp',100,0,0),('amplitude_ramp',0,.65,0),('chirp_and_ramp',-120,.5,0),('vibrato',0,0,0),('noisy',0,0,.009)]:
        phase=2*np.pi*(193*t+.5*slope*t*t)
        if name=='vibrato':phase+=.7*np.sin(2*np.pi*6*t)
        v=sum(w*np.sin(k*phase+.21*k) for k,w in enumerate([.23,.10,.055,.025],1))*(1+am*t)+noise*rng.standard_normal(len(t))
        clean=v.astype(np.float32)
        for n in (240,960,1920):
            a=12000-n//2;b=a+n;x=clean.copy();x[a:b]*=(1-.8*np.hanning(n)).astype(np.float32)
            yield name,n,x,clean,(a,b)

def run():
    totals={k:[] for k in (False,True)};wrong={k:0 for k in totals};guards=0
    for name,n,x,clean,span in fixtures():
        a,b=span;pin=digest(x);before=rmse(x[a:b]-clean[a:b]);row=[]
        for mode in totals:
            y,s=candidate(x,span,mode,known_synthetic=True);ratio=rmse(y[a:b]-clean[a:b])/before
            assert digest(x)==pin and y[:a].tobytes()==x[:a].tobytes() and y[b:].tobytes()==x[b:].tobytes()
            if s!='CANDIDATE':assert digest(y)==pin
            totals[mode].append((s,ratio));row.append((s,round(ratio,6)))
            y,s=candidate(clean,span,mode,known_synthetic=True);wrong[mode]+=s=='CANDIDATE'
        print(name,n,row)
    for mode,rows in totals.items():
        a=[r for s,r in rows if s=='CANDIDATE'];print('mode',mode,'cases',len(rows),'accepted',len(a),'improved',sum(r<1-1e-6 for r in a),'worse',sum(r>1+1e-6 for r in a),'worst_accepted',max(a,default=None),'wrong_clean_edits',wrong[mode])
    _,_,x,clean,span=next(fixtures());pin=digest(x)
    for mode in totals:
        for kwargs,want in [({},'SCOPE'),({'known_synthetic':True,'protected':[span]},'PROTECTED')]:
            y,s=candidate(x,span,mode,**kwargs);assert s==want and digest(y)==pin;guards+=1
        # Legitimate local expressive event between identical surrounding contexts.
        a,b=span;v=clean.copy();v[a:b]+= .15*np.hanning(b-a).astype(np.float32);_,s=candidate(v,span,mode,known_synthetic=True);print('WRONG_LOCAL_EVENT',mode,s)
    print('guards',guards)
if __name__=='__main__':run()
