"""Bounded pitch-synchronous local editing candidate; explicit epochs and target.
No automatic pitch targets, formant or naturalness qualification.
"""
import hashlib
import numpy as np

def edit_local_pitch(pcm, marks=None, cents=0, *, explicit_dev=False):
    x = np.asarray(pcm)
    if x.dtype != np.dtype("<f4") or x.ndim != 1 or not 4800 <= len(x) <= 1440000 or not np.isfinite(x).all() or np.max(np.abs(x)) > 1:
        raise ValueError("bounded normalized 48kHz mono PCM")
    if isinstance(cents,(bool,np.bool_)) or not isinstance(cents,(int,float,np.integer,np.floating)) or cents not in (-50,0,50):
        raise ValueError("bounded DEV target only")
    if cents == 0:
        return x.copy(), {"route":"NO_CHANGE","frames":len(x)}
    if explicit_dev is not True:
        raise ValueError("explicit candidate admission")
    m = np.asarray(marks)
    if m.ndim != 1 or m.dtype.kind not in "iu" or len(m) < 12 or len(m) > 2400 or np.any(m < 0) or np.any(m >= len(x)):
        raise ValueError("invalid epoch geometry")
    m=m.astype(np.int64)
    d=np.diff(m)
    if np.any(d<80) or np.any(d>960) or np.any(np.abs(np.diff(d)) > .25*d[:-1]):
        raise ValueError("unqualified epoch continuity")
    start,stop=int(m[1]),int(m[-2])
    n=stop-start
    if not 9600 <= n <= 144000:
        raise ValueError("bounded local support")
    period=np.r_[d[0],(d[:-1]+d[1:])/2,d[-1]]
    ratio=2.0**(float(cents)/1200)
    acc=np.zeros(n); weight=np.zeros(n)
    t=float(m[0])
    while t <= m[-1]:
        k=int(np.argmin(np.abs(m-t))); radius=int(round(1.15*period[k]))
        dst=int(round(t)); src=int(m[k])
        lo=max(-radius,start-dst,-src)
        hi=min(radius+1,stop-dst,len(x)-src)
        if hi>lo:
            a=np.arange(lo,hi); w=.5+.5*np.cos(np.pi*a/radius)
            pos=dst+a-start
            acc[pos]+=x[src+a]*w; weight[pos]+=w
        t+=float(np.interp(t,m,period))/ratio
    if np.min(weight) < 1e-6:
        raise ValueError("insufficient overlap support")
    z=acc/weight
    fade=min(960,n//4)
    g=np.ones(n); edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
    g[:fade]=edge; g[-fade:]=edge[::-1]
    y=x.copy()
    y[start:stop]=((1-g)*x[start:stop]+g*z).astype("<f4")
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:
        raise ValueError("unsafe output")
    return y, {"route":"DEV_LOCAL_PITCH_SYNCHRONOUS_OLA","cents":float(cents),"start":start,"stop":stop,"fade_frames":fade,"input_frames":len(x),"output_frames":len(y),"marks":len(m),"marks_sha256":hashlib.sha256(m.astype("<i8").tobytes()).hexdigest(),"input_sha256":hashlib.sha256(x.tobytes()).hexdigest(),"output_sha256":hashlib.sha256(y.tobytes()).hexdigest(),"formant_preservation":"NOT_ASSESSED","naturalness":"NOT_ASSESSED"}
