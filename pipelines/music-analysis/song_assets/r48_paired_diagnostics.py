"""Read-only deterministic paired G/E/R diagnostics. No renderer or authority.

All inputs are native float32 stereo. Caller verifies source, clock, map,
recipe and artifact pins before invoking. No new candidate is written.
"""
import math
import numpy as np

def require(ok,reason):
    if not ok:raise ValueError(reason)

def db(x):
    return 20*math.log10(max(float(x),1e-15))

def diagnose(g,e,r,rate,e_gain,r_gain):
    require(type(rate) is int and rate==44100,'RATE')
    require(all(isinstance(x,np.ndarray) and x.dtype==np.dtype('<f4') and x.ndim==2 and x.shape==g.shape and x.shape[1]==2 for x in (g,e,r)) and rate<=len(g)<=300*rate,'GEOMETRY')
    require(all(np.isfinite(x).all() for x in (g,e,r)),'NONFINITE')
    require(type(e_gain) in (int,float) and type(r_gain) in (int,float) and math.isfinite(e_gain) and math.isfinite(r_gain) and e_gain==-3 and -3<r_gain<0,'GAIN')
    ge=10**(e_gain/20);gr=10**(r_gain/20)
    residual=np.zeros(3);sum_sq=np.zeros((3,2));sum_g=np.zeros(2)
    env=[];max_step=0.;prev=None
    # Native nonoverlapping 1s diagnostics, including partial final window.
    for a in range(0,len(g),rate):
        u=g[a:a+rate].astype(np.float64)
        v=e[a:a+rate].astype(np.float64)/ge
        w=r[a:a+rate].astype(np.float64)/gr
        residual=np.maximum(residual,[np.max(np.abs(v-u)),np.max(np.abs(w-u)),np.max(np.abs(v-w))])
        powers=np.array([np.sum(x*x,axis=0) for x in (u,v,w)])
        sum_sq+=powers;sum_g+=np.sum(u,axis=0)
        rms=np.sqrt(np.mean(powers,axis=1)/len(u))
        # dB comparison only for meaningful-energy windows.
        if rms[0]>1e-3:env.append([abs(db(rms[1])-db(rms[0])),abs(db(rms[2])-db(rms[0]))])
        steps=np.max(np.abs(np.diff(u,axis=0))) if len(u)>1 else 0.
        if prev is not None:steps=max(steps,float(np.max(np.abs(u[0]-prev))))
        max_step=max(max_step,float(steps));prev=u[-1]
    require(np.min(sum_sq)>0 and env,'NO_MEASURABLE_SIGNAL')
    rms_g=np.sqrt(sum_sq[0]/len(g));dc=sum_g/len(g)
    peaks=[float(np.max(np.abs(x))) for x in (g,e,r)]
    return dict(frames=len(g),windows=(len(g)+rate-1)//rate,
        active_windows=len(env),e_normalized_max_error=float(residual[0]),
        r_normalized_max_error=float(residual[1]),er_normalized_max_error=float(residual[2]),
        envelope_delta_max_db=[float(v) for v in np.max(env,axis=0)],
        source_channel_dc_to_rms_db=[db(abs(d)/v) for d,v in zip(dc,rms_g)],
        source_channel_balance_db=db(rms_g[0]/rms_g[1]),
        source_crest_db=db(peaks[0]/np.sqrt(np.mean(rms_g*rms_g))),
        source_max_adjacent_step=float(max_step),
        endpoint_abs=[float(np.max(np.abs(g[0]))),float(np.max(np.abs(g[-1])))],
        sample_peak_dbfs=[db(x) for x in peaks],
        samples_over_unity=[int(np.count_nonzero(np.abs(x)>1)) for x in (g,e,r)],
        scalar_equivalent=bool(residual[2]<=4e-7 and max(residual[:2])<=2e-7),
        quality='NOT_ASSESSED')
