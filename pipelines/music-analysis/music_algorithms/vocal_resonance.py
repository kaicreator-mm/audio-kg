"""Bounded acoustic resonance and timbre descriptors, not phoneme recognition."""
import numpy as np
from scipy.signal import resample_poly
from scipy.linalg import solve_toeplitz
RATE=16000
SIZE=1024
AR_RATE=10000
def poles(samples,order):
    x=np.asarray(samples,dtype=float)
    if x.shape!=(SIZE,) or not np.isfinite(x).all() or order not in (10,12):raise ValueError("frame/order")
    x=x-x.mean()
    if np.linalg.norm(x)<1e-10:return []
    y=resample_poly(x,5,8)
    y=np.r_[y[0],y[1:]-.95*y[:-1]]*np.hanning(len(y))
    r=np.correlate(y,y,"full")[len(y)-1:len(y)+order]
    if r[0]<=1e-20:return []
    r=r/r[0];r[0]+=1e-7
    try:a=np.r_[1.,solve_toeplitz(r[:order],-r[1:])]
    except np.linalg.LinAlgError:return []
    out=[]
    for z in np.roots(a):
        if z.imag<=0 or not 0<abs(z)<1:continue
        f=float(np.angle(z)*AR_RATE/(2*np.pi));bw=float(-np.log(abs(z))*AR_RATE/np.pi)
        if 150<=f<=4700 and 20<=bw<=700:out.append({"hz":f,"bandwidth_hz":bw})
    return sorted(out,key=lambda x:x["hz"])
def describe(samples,pitch_hz=None):
    x=np.asarray(samples,dtype=float)
    if x.shape!=(SIZE,) or not np.isfinite(x).all():raise ValueError("frame")
    if pitch_hz is not None and (not np.isfinite(pitch_hz) or not 65<=pitch_hz<=1200):raise ValueError("pitch")
    y=x-x.mean();power=float(y@y)
    if power<1e-20:return {"state":"UNAVAILABLE","order10":[],"order12":[],"agreement":[],"lag_correlation":None,"high_band_share":None}
    a,b=poles(x,10),poles(x,12);agree=[]
    # Ordered nearest mutual candidates, not formant ordinal assignment.
    for u in a:
        if not b:break
        v=min(b,key=lambda v:abs(v["hz"]-u["hz"]))
        if min(a,key=lambda w:abs(w["hz"]-v["hz"])) is not u or abs(v["hz"]-u["hz"])>120:continue
        f=(u["hz"]+v["hz"])/2
        agree.append({"hz":f,"order_delta_hz":abs(u["hz"]-v["hz"]),"bandwidth_hz":(u["bandwidth_hz"]+v["bandwidth_hz"])/2,
                      "pitch_support":"UNKNOWN" if pitch_hz is None else ("SPARSE_HARMONICS" if f<1.5*pitch_hz else "NOT_EXCLUDED")})
    corr=None
    if pitch_hz is not None:
        lag=round(RATE/pitch_hz);u,v=y[:-lag],y[lag:];den=np.linalg.norm(u)*np.linalg.norm(v)
        corr=float(np.clip(u@v/den,-1,1)) if den>0 else None
    p=abs(np.fft.rfft(y*np.hanning(SIZE)))**2;f=np.fft.rfftfreq(SIZE,1/RATE)
    return {"state":"DESCRIPTIVE_ONLY","order10":a,"order12":b,"agreement":agree,"lag_correlation":corr,"high_band_share":float(p[f>=3000].sum()/p.sum()),"identity":"NOT_ASSESSED","phoneme":"NOT_ASSESSED"}
