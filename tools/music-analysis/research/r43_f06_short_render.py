"""Explicit short-span PSOLA engineering candidate, not target inference or quality."""
import hashlib
import math
import numpy as np

RATE=48000
MIN=6144
MAX=24000


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def render(pcm, support, observed_hz, cents, *, explicit_dev=False):
    if (type(pcm) is not np.ndarray or pcm.dtype != np.dtype('<f4') or pcm.ndim!=1
            or not MIN<=len(pcm)<=30*RATE or not np.isfinite(pcm).all() or np.any(abs(pcm)>1)):
        raise ValueError('bounded mono48k float32')
    if (type(support) is not tuple or len(support)!=2 or any(type(k) is not int for k in support)):
        raise ValueError('explicit support')
    a,b=support
    if not (0<=a<b<=len(pcm) and MIN<=b-a<=MAX):
        raise ValueError('short support bounds')
    if type(observed_hz) not in (float,int) or not math.isfinite(observed_hz) or not 80<=observed_hz<=600:
        raise ValueError('explicit observed F0')
    if type(cents) not in (int,float) or cents not in (-50,0,50):
        raise ValueError('fixed bounded shift')
    source=np.frombuffer(pcm.tobytes(),dtype='<f4')
    def result(y,state,**extra):
        return y,dict(state=state,rate=RATE,frames=len(y),support=support,observed_hz=observed_hz,
                      cents=cents,input_sha256=digest(source),output_sha256=digest(y),
                      execution_authority=False,quality='NOT_ASSESSED',**extra)
    def abstain(reason):
        return result(source.copy(),'ABSTAIN',reason=reason)
    if cents==0:
        return result(source.copy(),'NO_CHANGE')
    if explicit_dev is not True:
        raise ValueError('explicit engineering admission required')
    v=source[a:b].astype(float); n=len(v); p=RATE/observed_hz
    centered=v-v.mean()
    if np.sqrt(np.mean(centered**2))<.005:
        return abstain('LOW_ENERGY')
    # Refuse aperiodic input or an observed period unsupported by PCM.
    k=int(round(p)); u=centered[:-k]; w=centered[k:]
    if np.dot(u,w)/max(1e-20,math.sqrt(np.dot(u,u)*np.dot(w,w)))<.85:
        return abstain('PERIODICITY')
    radius=int(math.ceil(1.15*p)); margin=radius+2
    if n<2*margin+6*p:
        return abstain('INSUFFICIENT_CYCLES')
    start=margin+int(np.argmax(v[margin:margin+int(round(p))]))
    marks=[start]
    while True:
        pred=marks[-1]+p
        lo=max(marks[-1]+1,int(math.ceil(pred-.15*p)))
        hi=min(n-margin,int(math.floor(pred+.15*p))+1)
        if hi<=lo or pred+.15*p>=n-margin:break
        m=lo+int(np.argmax(v[lo:hi]));marks.append(m)
    m=np.asarray(marks,dtype=int)
    if len(m)<7 or np.any(abs(np.diff(m)-p)>.15*p):
        return abstain('EPOCH_CONTINUITY')
    # Restrict to complete source grains and an interior output interval.
    left,right=int(m[1]),int(m[-2]); length=right-left
    if length<4*p:
        return abstain('INSUFFICIENT_INTERIOR')
    ratio=2**(cents/1200); acc=np.zeros(length); weight=np.zeros(length)
    t=float(m[0]); offsets=np.arange(-radius,radius+1)
    win=.5+.5*np.cos(np.pi*offsets/radius)
    while t<=m[-1]+1e-9:
        j=int(np.argmin(abs(m-t))); dst=int(round(t)); src=int(m[j])
        pos=dst+offsets-left; keep=(pos>=0)&(pos<length)
        acc[pos[keep]]+=v[src+offsets[keep]]*win[keep]
        weight[pos[keep]]+=win[keep]
        t+=p/ratio
    if np.min(weight)<1e-6:
        return abstain('OVERLAP_COVERAGE')
    z=acc/weight; fade=min(int(round(p)),length//4)
    if fade<2:return abstain('FADE_SUPPORT')
    if length-2*fade<4*p:return abstain('INSUFFICIENT_UNFADED_CYCLES')
    g=np.ones(length); edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
    g[:fade]=edge;g[-fade:]=edge[::-1]
    y=source.copy(); y[a+left:a+right]=((1-g)*v[left:right]+g*z).astype('<f4')
    # Restore endpoint bytes explicitly, including sign of zero.
    y[a+left]=source[a+left];y[a+right-1]=source[a+right-1]
    if not np.isfinite(y).all() or np.any(abs(y)>1):return abstain('OUTPUT_GUARD')
    if y.tobytes()==source.tobytes():return abstain('NO_EFFECT')
    return result(y,'RENDERED',edit_support=(a+left,a+right),fade_frames=fade,
                  epochs=len(m),epoch_sha256=digest((m+a).astype('<i8')),minimum_overlap=float(weight.min()))
