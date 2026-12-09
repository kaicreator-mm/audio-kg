"""V02-R2 bounded harmonic-source diagnostic, not vocal identity or F0 truth.

Use exact existing pitch hypotheses, not a new pitch search. Report both
channels of evidence (estimated vocal and residual) and octave alternatives.
A periodic instrument can satisfy every harmonic test; no vocal gate here.
"""
import math
import numpy as np
RATE=16000
SIZE=2048
NFFT=8192
HARMONICS=6
MIN_HZ=65.
MAX_HZ=1200.
def require(ok,msg):
    if not ok:raise ValueError(msg)
def spectrum(x):
    x=np.asarray(x,dtype=np.float64)
    require(x.shape==(SIZE,) and np.isfinite(x).all(),"finite 2048-frame input")
    return np.abs(np.fft.rfft((x-x.mean())*np.hanning(SIZE),n=NFFT))**2
def harmonic_evidence(power,hz):
    require(math.isfinite(hz) and MIN_HZ<=hz<=MAX_HZ,"F0 range")
    require(power.shape==(NFFT//2+1,) and np.isfinite(power).all() and np.all(power>=0),"spectrum")
    df=RATE/NFFT;rows=[]
    for k in range(1,HARMONICS+1):
        f=hz*k
        if f+hz*.25>=RATE/2:break
        # Fixed 10Hz half-width; narrow and disjoint at the minimum F0.
        center=int(round(f/df));half=int(math.ceil(10/df))
        band=power[center-half:center+half+1]
        # Matched bins at +/- one-quarter harmonic spacing, outside peak.
        shift=int(round(hz*.25/df))
        l=power[center-shift-half:center-shift+half+1];r=power[center+shift-half:center+shift+half+1]
        # For low F0 sidebands may touch the harmonic; record actual rule
        # and interpret as local contrast, not isolated harmonic power.
        require(len(l)==len(r)==len(band),"band geometry")
        peak=float(band.sum());background=float((l.sum()+r.sum())*.5)
        rows.append({"harmonic":k,"center_hz":f,"band_power":peak,"side_power":background})
    total=sum(x["band_power"] for x in rows);bg=sum(x["side_power"] for x in rows)
    odd=sum(x["band_power"] for x in rows if x["harmonic"]%2)
    # No arbitrary absolute-amplitude floor. Exact zero is explicitly absent.
    return {"f0_hz":float(hz),"harmonics":len(rows),"band_power":total,
        "side_power":bg,"contrast_fraction":(total-bg)/(total+bg) if total+bg>0 else None,
        "odd_fraction":odd/total if total>0 else None,"fundamental_fraction":rows[0]["band_power"]/total if total>0 else None,
        "peaks":rows}
def compare(vocal,residual,stem_hz,mix_hz=None):
    """Same-window comparison. An octave pair is recorded, never corrected."""
    require(MIN_HZ<=stem_hz<=MAX_HZ and math.isfinite(stem_hz),"stem F0 range")
    v,r=spectrum(vocal),spectrum(residual)
    def row(h):
        a,b=harmonic_evidence(v,h),harmonic_evidence(r,h)
        x,y=a["band_power"],b["band_power"]
        return {"vocal":a,"residual":b,"vocal_harmonic_share":x/(x+y) if x+y>0 else None}
    z={"stem":row(stem_hz),"octave_pair":None,"identity":"NOT_ASSESSED","f0_truth":"NOT_ASSESSED"}
    if mix_hz is not None:
        require(math.isfinite(mix_hz) and MIN_HZ<=mix_hz<=MAX_HZ,"mix F0 range")
        delta=1200*math.log2(mix_hz/stem_hz)
        if abs(abs(delta)-1200)<=50:
            lo=min(mix_hz,stem_hz);hi=max(mix_hz,stem_hz)
            z["octave_pair"]={"delta_cents":delta,"lower":row(lo),"upper":row(hi)}
    return z
