"""Explicit note-center correction candidate, not automatic musical target inference."""
import numpy as np
from .vocal_local_pitch_edit import edit_local_pitch

def plan_center(observed_hz, target_hz):
    f=np.asarray(observed_hz,dtype=float)
    if f.ndim!=1 or len(f)<12 or not np.isfinite(f).all() or np.any((f<50)|(f>600)):
        return {"state":"ABSTAIN_UNVOICED_OR_INVALID"}
    if isinstance(target_hz,(bool,np.bool_)) or not isinstance(target_hz,(int,float,np.integer,np.floating)) or not np.isfinite(target_hz) or not 50<=target_hz<=600:
        return {"state":"ABSTAIN_TARGET_REQUIRED"}
    delta=float(np.median(1200*np.log2(f/target_hz)))
    if abs(delta)<=10:
        return {"state":"NO_CHANGE","offset_cents":delta,"cents":0}
    if abs(abs(delta)-50)>12:
        return {"state":"ABSTAIN_UNQUALIFIED_OFFSET","offset_cents":delta}
    return {"state":"EXPLICIT_CENTER_CORRECTION_DEV","offset_cents":delta,"cents":-50 if delta>0 else 50,"target_hz":float(target_hz)}

def track_epochs(pcm, pitch_rows, start, stop):
    """Input-only local crest tracker, not ground-truth glottal epochs."""
    x=np.asarray(pcm); p=np.asarray(pitch_rows,dtype=float)
    if p.ndim!=2 or p.shape[1]!=2 or len(p)<12 or not np.isfinite(p).all() or np.any(np.diff(p[:,0])<=0) or np.any((p[:,1]<80)|(p[:,1]>600)):
        return None
    if not (0<=start<stop<=len(x)) or p[0,0]>start or p[-1,0]<stop:
        return None
    if np.max(np.diff(p[:,0]))>1200:return None
    def period(t):return 48000/float(np.interp(t,p[:,0],p[:,1]))
    seed_end=min(stop,start+int(period(start)))
    m=[start+int(np.argmax(x[start:seed_end]))]
    while True:
        per=period(m[-1]); pred=m[-1]+per
        lo=max(m[-1]+80,int(pred-.15*per)); hi=min(stop,int(pred+.15*per)+1)
        if hi<=lo or pred+.15*per>=stop:break
        m.append(lo+int(np.argmax(x[lo:hi])))
        if len(m)>2400:return None
    if len(m)<12:return None
    d=np.diff(m)
    if np.any(d<80) or np.any(d>960) or np.any(np.abs(np.diff(d))>.25*d[:-1]):return None
    if not 9600<=m[-2]-m[1]<=144000:return None
    return np.array(m,dtype=np.int64)

def correct_center(pcm, marks, observed_hz, target_hz, *, explicit_dev=False):
    plan=plan_center(observed_hz,target_hz)
    if plan["state"]!="EXPLICIT_CENTER_CORRECTION_DEV":
        y,q=edit_local_pitch(pcm)
        return y,{"plan":plan,"render":q}
    y,q=edit_local_pitch(pcm,marks,plan["cents"],explicit_dev=explicit_dev)
    return y,{"plan":plan,"render":q}
