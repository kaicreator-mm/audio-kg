"""F07-M01 independent reference-conditioned harmonic-envelope regression.
Bounded stationary/quasi-stationary voiced engineering route; not author model,
blind repair, identity assessment or live runner. Conservative whole-support
abstention when a voiced frame lacks reliable support.
"""
import copy,hashlib
import numpy as np
from scipy.signal import stft,istft,find_peaks
from .vocal_reference_envelope import compensate_envelope
SCOPE="R42_F07_T3_SYNTHETIC_ONLY"
LIMITS=dict(cpu_threads=2,gpu_bytes=0,memory_bytes=1073741824,disk_bytes=0,timeout_seconds=60)
FFT=2048;HOP=512;RATE=48000;KNOTS=np.arange(0,6500,500,dtype=float)
CAP=3*np.log(10)/20
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def valid(x):
    return type(x) is np.ndarray and x.dtype==np.dtype("<f4") and x.ndim==1 and 4800<=len(x)<=720000 and np.isfinite(x).all() and np.max(abs(x))<=1
def binding(x,ref,a,b,route,ratio,authority_ref):
    need(valid(x) and valid(ref) and x.shape==ref.shape,"aligned bounded mono48k")
    need(type(a) is int and type(b) is int and 0<=a<b<=len(x) and 9600<=b-a<=144000,"local support")
    need(route in ("HARMONIC","FULL_BIN","EXACT_X41","WARP"),"route")
    need(type(ratio) in (int,float) and ((route=="WARP" and ratio==1.1) or (route!="WARP" and ratio==1)),"neutral restoration or distinct bounded warp")
    need(type(authority_ref) is str and bool(authority_ref),"authority")
    return dict(scope=SCOPE,source_sha256=sha(x),reference_sha256=sha(ref),clock=dict(sample_rate_hz=RATE,frames=len(x),channels=1),
                support=[a,b],route=route,ratio=ratio,authority_ref=authority_ref,resources=copy.deepcopy(LIMITS))
def f0(v):
    # Input-only low-band peak, guarded by harmonic agreement in the same window.
    if len(v)<2048 or np.sqrt(np.mean(v*v))<.005:return None
    w=v[:2048]*np.hanning(2048);p=abs(np.fft.rfft(w,4096))
    hz=np.fft.rfftfreq(4096,1/RATE)
    peaks,_=find_peaks(p)
    low=[k for k in peaks if 80<=hz[k]<=600 and p[k]>=.22*np.max(p)]
    if not low:return None
    k=low[0];a,b,c=np.log(np.maximum(p[k-1:k+2],1e-20));d=a-2*b+c
    h=(k+(.5*(a-c)/d if abs(d)>1e-12 else 0))*RATE/4096
    if not 80<=h<=600:return None
    band=(hz>=80)&(hz<=5500)
    dist=abs(hz/h-np.rint(hz/h))*h
    frac=float(np.sum(p[band&(dist<=42)]**2)/max(np.sum(p[band]**2),1e-20))
    if frac<.68:return None
    return float(h),frac
def design(f):
    f=np.asarray(f,dtype=float)
    j=np.clip(np.searchsorted(KNOTS,f,side="right")-1,0,len(KNOTS)-2)
    u=np.clip((f-KNOTS[j])/500,0,1)
    A=np.zeros((len(f),len(KNOTS)));A[np.arange(len(f)),j]=1-u;A[np.arange(len(f)),j+1]=u
    return A
def regress(f,mag,w):
    A=design(f);log=np.log(np.maximum(mag,1e-12));w=w/max(float(np.max(w)),1e-20)
    D=np.diff(np.eye(len(KNOTS)),n=2,axis=0)
    coef=np.linalg.solve(A.T@(w[:,None]*A)+.12*(D.T@D)+1e-6*np.eye(len(KNOTS)),A.T@(w*log))
    residual=float(np.sqrt(np.sum(w*(A@coef-log)**2)/max(w.sum(),1e-20)))
    return coef,residual
def peaks(z,h,freq):
    mag=abs(z);floor=max(float(np.max(mag))*1e-3,1e-10)
    obs=[]
    for k in range(1,int(5000/h)+1):
        center=k*h;j=int(round(center/(RATE/FFT)))
        if j<2 or j>=len(mag)-2:continue
        q=int(j-1+np.argmax(mag[j-1:j+2]))
        if mag[q]<floor*4 or abs(freq[q]-center)>40:continue
        # Quadratic log-magnitude peak correction; physical-frequency coordinate
        # from independently estimated harmonic period, not reference-bin index.
        a,b,c=np.log(np.maximum(mag[q-1:q+2],floor));d=a-2*b+c
        off=float(np.clip(.5*(a-c)/d,-.5,.5)) if d<-1e-12 else 0.
        value=float(np.exp(b-.25*(a-c)*off))
        # Signal-to-interharmonic floor proxy, estimated from midpoints.
        side=int(max(2,round(h/(2*(RATE/FFT)))))
        n=max(floor,float(np.median([mag[max(0,q-side)],mag[min(len(mag)-1,q+side)]])))
        if value/n<3:continue
        obs.append([center,value,min(1.,value/(10*n))])
    return np.array(obs,dtype=float).reshape(-1,3)
def full_obs(z,freq,lo,hi):
    m=abs(z);floor=max(float(np.max(m))*1e-3,1e-10)
    sel=(freq>=lo)&(freq<=hi)&(m>floor)
    return freq[sel],m[sel],np.sqrt(m[sel])
def output(x,v,a,b):
    fade=min(960,(b-a)//4);w=np.ones(b-a);edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
    w[:fade]=edge;w[-fade:]=edge[::-1]
    y=x.copy();y[a:b]=((1-w)*x[a:b].astype(float)+w*v[:b-a]).astype("<f4")
    need(np.isfinite(y).all() and np.max(abs(y))<=1 and np.array_equal(y[:a],x[:a]) and np.array_equal(y[b:],x[b:]) and y[a]==x[a] and y[b-1]==x[b-1],"output support")
    return y
def receipt(x,y,ref,a,b,route,state,ratio,**kw):
    return dict(scope=SCOPE,route=route,state=state,ratio=ratio,source_sha256=sha(x),reference_sha256=sha(ref),output_sha256=sha(y),support=[a,b],frames=len(y),fade_frames=960,
                execution_authority=False,professional_quality="NOT_ASSESSED",**kw)
def core(x,ref,a,b,route,ratio):
    if route!="WARP" and np.array_equal(x[a:b],ref[a:b]):
        return x.copy(),receipt(x,x,ref,a,b,route,"NO_CHANGE",ratio,reason="IDENTITY")
    v=x[a:b].astype(float);r=ref[a:b].astype(float)
    opts=dict(fs=RATE,nperseg=FFT,noverlap=FFT-HOP)
    freq,t,z=stft(v,**opts);_,_,rz=stft(r,**opts)
    gains=np.zeros(z.shape);rows=[];f0s=[]
    for j,sec in enumerate(t):
        k=int(round(sec*RATE));l=k-FFT//2;h=l+FFT
        if l<0 or h>len(v):continue
        fx=f0(v[l:h]);fr=f0(r[l:h])
        if fx is None or fr is None:
            return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="UNVOICED_OR_UNCERTAIN_FRAME",failed_frame=j)
        px=peaks(z[:,j],fx[0],freq);pr=peaks(rz[:,j],fr[0],freq)
        if min(len(px),len(pr))<8:
            return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="WEAK_HARMONIC_SUPPORT",failed_frame=j)
        lo=max(px[0,0],pr[0,0]);hi=min(px[-1,0],pr[-1,0])
        if hi-lo<2400:
            return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="INSUFFICIENT_COMMON_SUPPORT",failed_frame=j)
        if route=="FULL_BIN":
            xx=full_obs(z[:,j],freq,lo,hi);rr=full_obs(rz[:,j],freq,lo,hi)
            if min(len(xx[0]),len(rr[0]))<8:return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="WEAK_FULL_BIN_SUPPORT")
            cx,ex=regress(*xx);cr,er=regress(*rr);confidence=1.
        else:
            cx,ex=regress(px[:,0],px[:,1],px[:,2]);cr,er=regress(pr[:,0],pr[:,1],pr[:,2])
            confidence=min(fx[1],fr[1])*min(1.,float(np.mean(px[:,2])),float(np.mean(pr[:,2])))/(1+ex+er)
            if max(ex,er)>.65 or confidence<.3:return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="FIT_UNCERTAINTY",failed_frame=j)
        mask=(freq>=lo)&(freq<=hi)
        if route=="WARP":
            mask&=(freq/ratio>=lo)&(freq/ratio<=hi)
            residual=design(freq[mask]/ratio)@cx-design(freq[mask])@cx
        else:residual=design(freq[mask])@(cr-cx)
        # taper residual within common physical support rather than applying
        # unconstrained extrapolation at unsupported bins.
        f=freq[mask];taper=np.clip(np.minimum(f-lo,hi-f)/250,0,1)
        gains[mask,j]=np.clip(residual*confidence*taper,-CAP,CAP)
        f0s.append(fx[0]);rows.append(dict(frame=j,source_f0=fx[0],reference_f0=fr[0],source_harmonics=len(px),reference_harmonics=len(pr),
            source_observations=px.tolist(),reference_observations=pr.tolist(),source_coef=cx.tolist(),reference_coef=cr.tolist(),source_fit_residual=ex,reference_fit_residual=er,
            common_support_hz=[float(lo),float(hi)],confidence=float(confidence),applied_bins=int(np.count_nonzero(gains[:,j])),applied_gain_sha256=sha(gains[:,j].astype("<f8")),max_gain_db=float(np.max(abs(gains[:,j]))*20/np.log(10))))
    if not rows:return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="NO_SUPPORTED_FRAMES")
    changed=z*np.exp(gains)
    phase=float(np.max(abs(np.angle(changed*np.conj(z)))[abs(z)>1e-10]))
    _,y=istft(changed,**opts);need(len(y)>=len(v),"OLA length")
    y=output(x,y,a,b)
    obs=[]
    for j,sec in enumerate(t):
        k=int(round(sec*RATE));l=k-FFT//2;h=l+FFT
        if l<960 or h>len(v)-960:continue
        oldf=f0(v[l:h]);newf=f0(y[a+l:a+h].astype(float))
        if oldf is None or newf is None:return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="POST_F0_UNCERTAIN")
        obs.append(abs(1200*np.log2(newf[0]/oldf[0])))
    med=float(np.median(obs)) if obs else None
    if med is None or med>15:return x.copy(),receipt(x,x,ref,a,b,route,"ABSTAIN",ratio,reason="PITCH_GUARD",f0_error_cents=med)
    return y,receipt(x,y,ref,a,b,route,"RENDERED" if not np.array_equal(x,y) else "NO_CHANGE",ratio,
        rows=rows,applied_gain_sha256=sha(gains.astype("<f8")),max_gain_db=float(np.max(abs(gains))*20/np.log(10)),phase_residual_rad=phase,
        f0_median_abs_change_cents=med,guard_frames=len(obs),outside_exact=True,neutral_warp=ratio==1)
def run(x,ref=None,a=None,b=None,route=None,ratio=1,*,authority_ref=None,authorize=None):
    need(valid(x),"bounded PCM")
    if route is None:
        need(ref is None and a is None and b is None and ratio==1,"no implicit reference/recipe")
        return x.copy(),dict(scope=SCOPE,state="NOT_RUN",route="NO_CHANGE",source_sha256=sha(x),output_sha256=sha(x),execution_authority=False)
    q=binding(x,ref,a,b,route,ratio,authority_ref)
    try:ok=callable(authorize) and authorize(copy.deepcopy(q)) is True
    except Exception:ok=False
    need(ok,"exact reference/authority unresolved")
    if route=="EXACT_X41":
        y,r=compensate_envelope(x,ref,a,b,explicit_dev=True)
        return y,receipt(x,y,ref,a,b,route,"NO_CHANGE" if np.array_equal(x,y) else "RENDERED",ratio,legacy=r)
    return core(x,ref,a,b,route,ratio)
