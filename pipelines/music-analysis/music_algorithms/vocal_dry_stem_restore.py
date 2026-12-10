"""Bounded C03 known-degradation restoration; no blind separation or dry truth."""
import hashlib
import numpy as np
from scipy.signal import lfilter
from .vocal_production_dsp import _pcm

def _result(x,y,route,**extra):
    if len(y)!=len(x) or not np.isfinite(y).all() or np.max(abs(y))>1:
        raise ValueError("unsafe restoration")
    y=y.astype("<f4")
    return y,dict(route=route,frames=len(y),input_sha256=hashlib.sha256(x.tobytes()).hexdigest(),output_sha256=hashlib.sha256(y.tobytes()).hexdigest(),**extra)

def _reflection_kernel(reflections):
    if type(reflections) not in (tuple,list) or not 1<=len(reflections)<=3:
        raise ValueError("explicit sparse reflections")
    last=0;total=0.
    for p in reflections:
        if type(p) not in (tuple,list) or len(p)!=2:raise ValueError("reflection pair")
        delay,g=p
        if type(delay) is not int or not 480<=delay<=9600 or delay<=last:raise ValueError("ordered bounded delays")
        if isinstance(g,(bool,np.bool_)) or not isinstance(g,(float,int,np.floating,np.integer)) or not np.isfinite(g) or g==0:raise ValueError("finite nonzero gain")
        total+=abs(float(g));last=delay
    if total>.6:raise ValueError("inverse gain bound")
    h=np.zeros(last+1);h[0]=1
    for delay,g in reflections:h[delay]=g
    return h,total

def cancel_reflections(pcm, reflections=None, *, explicit_dev=False):
    x=_pcm(pcm)
    if explicit_dev is not True:return _result(x,x.copy(),"NO_CHANGE")
    h,total=_reflection_kernel(reflections)
    # Sparse causal recurrence: y[t] = x[t] - sum(g*y[t-delay]).
    # Block size <= minimum delay so all feedback samples precede this block.
    # Algebraically equivalent to lfilter([1],h,x) with zero initial history.
    y=x.astype(float).copy();step=reflections[0][0]
    for a in range(0,len(y),step):
        b=min(a+step,len(y))
        for delay,g in reflections:
            lo=max(a,delay)
            if lo<b:y[lo:b]-=float(g)*y[lo-delay:b-delay]
    return _result(x,y,"DEV_EXPLICIT_SPARSE_REFLECTION_INVERSE",reflections=[list(p) for p in reflections],inverse_linf_gain_bound=1/(1-total),latency_samples=0,history="ZERO_INITIAL_HISTORY",tail="TRUNCATED_TO_INPUT")

def cancel_leakage(pcm, leakage_reference=None, calibration=None, *, explicit_dev=False):
    x=_pcm(pcm)
    if explicit_dev is not True:return _result(x,x.copy(),"NO_CHANGE")
    r=_pcm(leakage_reference)
    if r.shape!=x.shape:raise ValueError("aligned reference")
    if type(calibration) not in (tuple,list) or len(calibration)!=2 or any(type(k) is not int for k in calibration):
        raise ValueError("explicit target-free calibration interval")
    a,b=calibration
    if not 0<=a<b<=len(x) or not 4800<=b-a<=48000 or len(x)-(b-a)<4800:
        raise ValueError("bounded calibration and held support")
    u=r[a:b].astype(float);v=x[a:b].astype(float)
    energy=float(np.dot(u,u))
    if energy/len(u)<1e-6:raise ValueError("ill-conditioned calibration")
    coef=float(np.dot(u,v)/energy)
    if not np.isfinite(coef) or abs(coef)>.6:raise ValueError("coefficient bound")
    y=x.astype(float)-coef*r.astype(float)
    return _result(x,y,"DEV_ALIGNED_LEAKAGE_REFERENCE_CANCELLATION",reference_sha256=hashlib.sha256(r.tobytes()).hexdigest(),calibration=[a,b],calibration_reference_mean_square=energy/len(u),coefficient=coef,calibration_target_free="EXTERNAL_ASSERTION_ONLY",latency_samples=0)
