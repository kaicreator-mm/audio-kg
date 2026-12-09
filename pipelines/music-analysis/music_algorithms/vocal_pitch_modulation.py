"""Pitch modulation evidence on continuous voiced runs, not technique classification."""
import numpy as np
RATE=16000
HOP=256
WINDOW=60
STRIDE=30
FREQ=np.arange(3.,9.001,.1)

def describe(hz):
    f=np.asarray(hz,dtype=float)
    if f.shape!=(WINDOW,) or not np.isfinite(f).all() or np.any(f<=0):raise ValueError("60 finite positive pitches")
    y=1200*np.log2(f/np.median(f));t=np.arange(WINDOW)*HOP/RATE;t-=t.mean()
    trend=np.column_stack([np.ones(WINDOW),t])
    beta=np.linalg.lstsq(trend,y,rcond=None)[0]
    residual=y-trend@beta;power=float(residual@residual)
    best=None
    if power>1e-12:
        for freq in FREQ:
            wave=np.column_stack([np.sin(2*np.pi*freq*t),np.cos(2*np.pi*freq*t)])
            # Orthogonalize the sinusoidal basis against intercept and slope.
            wave-=trend@np.linalg.lstsq(trend,wave,rcond=None)[0]
            a=np.linalg.lstsq(wave,residual,rcond=None)[0]
            err=residual-wave@a;explained=max(0.,min(1.,1-float(err@err)/power))
            if best is None or explained>best[0]:best=(explained,float(freq),float(np.linalg.norm(a)))
    rms=float(np.sqrt(power/WINDOW));slope=float(beta[1])
    explained,frequency,amplitude=best if best is not None else (0.,None,0.)
    jump=float(np.max(np.abs(np.diff(y))))
    # Reject a large instantaneous discontinuity rather than label it as modulation.
    valid=jump<=300
    return {"slope_cents_per_second":slope,"residual_rms_cents":rms,
            "modulation_hz":frequency,"modulation_amplitude_cents":amplitude,
            "explained_fraction":explained,"max_step_cents":jump,
            "modulation_candidate":bool(valid and frequency is not None and 4<=frequency<=8 and amplitude>=15 and explained>=.65),
            "glide_candidate":bool(valid and abs(slope)>=100 and rms<=20),
            "steady_candidate":bool(valid and abs(slope)<30 and rms<15),
            "identity":"NOT_ASSESSED"}

def windows(rows):
    """(integer sample index, Hz); 0/null breaks run; no missing-clock bridging."""
    run=[];out=[];last=None
    def flush():
        for i in range(0,len(run)-WINDOW+1,STRIDE):
            q=run[i:i+WINDOW]
            out.append({"start_sample":q[0][0],"last_sample":q[-1][0],"evidence":describe([h for _,h in q])})
    for t,h in rows:
        if type(t)!=int or t<0 or (last is not None and t<=last):raise ValueError("invalid clock")
        if h is not None and (not np.isfinite(h) or h<0):raise ValueError("invalid pitch")
        if h is None or h==0 or (last is not None and t-last!=HOP):
            flush();run=[]
        if h is not None and h>0:run.append((t,h))
        last=t
    flush()
    return out
