"""Gap-safe pitch-contour segmentation; not a score transcription."""
import numpy as np
from .vocal_pitch_modulation import windows
HOP=256

def _runs(rows):
    run=[];last=None
    for t,h in rows:
        if type(t)!=int or t<0 or (last is not None and t<=last):raise ValueError("invalid clock")
        if h is not None and (not np.isfinite(h) or h<0):raise ValueError("invalid pitch")
        if h is None or h==0 or (last is not None and t-last!=HOP):
            if run:yield run
            run=[]
        if h is not None and h>0:run.append((t,float(h)))
        last=t
    if run:yield run

def segment(rows,method="robust"):
    if method not in ("robust","rounded"):raise ValueError("invalid method")
    out=[]
    for run in _runs(rows):
        hz=np.array([h for _,h in run]);y=1200*np.log2(hz/440);n=len(y)
        boundaries=[0]
        if method=="rounded":
            notes=np.rint(y/100)
            boundaries.extend(i for i in range(1,n) if notes[i]!=notes[i-1])
        else:
            for i in range(5,n-4):
                if i-boundaries[-1]<5 or abs(y[i]-y[i-1])<45:continue
                a,b=y[i-5:i],y[i:i+5];ma,mb=np.median(a),np.median(b)
                # A step must dominate neighboring motion, not just cross a pitch threshold.
                local_motion=max(np.max(abs(np.diff(a))),np.max(abs(np.diff(b))))
                if abs(y[i]-y[i-1])<=2*local_motion:continue
                if abs(mb-ma)>=80 and max(np.median(abs(a-ma)),np.median(abs(b-mb)))<=35:
                    boundaries.append(i)
        boundaries.append(n)
        for a,b in zip(boundaries,boundaries[1:]):
            q=run[a:b];pitch=y[a:b]
            out.append({"start_sample":q[0][0],"last_sample":q[-1][0],"frames":len(q),
                        "median_pitch_hz":float(np.median(hz[a:b])),
                        "pitch_iqr_cents":float(np.percentile(pitch,75)-np.percentile(pitch,25)),
                        "short_run":len(q)<5,"modulation_windows":windows(q),
                        "identity":"NOT_ASSESSED"})
    return out
