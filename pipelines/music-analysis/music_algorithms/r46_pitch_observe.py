"""Generated-only waveform F0 and epoch proposal; not calibrated real vocal truth."""
import numpy as np
from .vocal_note_center_correction import track_epochs
from .vocal_phase_epoch_tracking import track_correlated_epochs
from .r46_pitch_control import render_note

def _frame_pitch(frame):
    """ACF periodicity plus spectral peak challenger; rejects harmonic dominance."""
    x = np.asarray(frame, dtype=float)
    x = x - x.mean()
    if np.sqrt(np.mean(x*x)) < .005:
        return None
    lo, hi = 80, 600
    # Period normalized by overlap energy; use first strong local maximum.
    lags = np.arange(lo, hi+1)
    ac = np.array([np.dot(x[:-k],x[k:])/max(1e-20,np.linalg.norm(x[:-k])*np.linalg.norm(x[k:])) for k in lags])
    peaks = np.flatnonzero((ac[1:-1]>=ac[:-2])&(ac[1:-1]>ac[2:]))+1
    peaks = peaks[ac[peaks] >= max(.85, .93*float(ac.max()))]
    if not len(peaks):
        return None
    k=int(peaks[0])
    den=ac[k-1]-2*ac[k]+ac[k+1]
    lag=float(lags[k]+(.5*(ac[k-1]-ac[k+1])/den if abs(den)>1e-12 else 0))
    f_ac=48000/lag
    spec=np.abs(np.fft.rfft(x*np.hanning(len(x)),n=16384))
    # Include harmonics up to 1800 Hz so dominance at an octave is not hidden.
    a,b=int(np.ceil(80*16384/48000)),int(np.floor(1800*16384/48000))
    j=a+int(np.argmax(spec[a:b+1]))
    v=np.log(np.maximum(spec[j-1:j+2],1e-20))
    den=v[0]-2*v[1]+v[2]
    f_sp=(j+(.5*(v[0]-v[2])/den if abs(den)>1e-12 else 0))*48000/16384
    if not 80<=f_sp<=600 or abs(1200*np.log2(f_ac/f_sp))>35:
        return None
    return f_ac,float(ac[k])

def observe_note(pcm, start, stop):
    """Use native sample clock, require contiguous support; no padding or gap fill."""
    x=np.asarray(pcm)
    if x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError("invalid PCM")
    if type(start) is not int or type(stop) is not int or not 960<=start<stop<=len(x)-960 or not 12000<=stop-start<=144000:
        return {"state":"ABSTAIN","reason":"INVALID_SUPPORT"}
    centers=np.arange(start,stop+1,480,dtype=int)
    if centers[-1]!=stop:
        centers=np.r_[centers,stop]
    rows=[]; confidence=[]
    for t in centers:
        v=_frame_pitch(x[t-960:t+960])
        if v is None:
            return {"state":"ABSTAIN","reason":"F0_DISAGREEMENT_OR_UNVOICED","frame":int(t)}
        f,c=v
        rows.append((t,f));confidence.append(c)
    p=np.asarray(rows)
    a=track_epochs(x,p,start,stop)
    b=track_correlated_epochs(x,p,start,stop)
    if a is None or b is None or len(a)!=len(b):
        return {"state":"ABSTAIN","reason":"EPOCH_TRACK_REFUSAL"}
    if np.max(np.abs(a-b))> .12*np.median(np.diff(a)):
        return {"state":"ABSTAIN","reason":"EPOCH_DISAGREEMENT"}
    # Both trackers share input F0 and initial seed; agreement is not independence.
    return {"state":"PROPOSAL","pitch_rows":p,"confidence":np.asarray(confidence),"marks":b,
            "agreement":"ACF_SPECTRAL_AND_SHARED_SEED_EPOCH_CHALLENGERS","calibration":"UNASSESSED"}

def render_observed_note(pcm, start, stop, target_hz, *, editable, protected=(), generated_dev=False):
    x=np.asarray(pcm)
    if generated_dev is not True:
        return x.copy(),{"state":"ABSTAIN","reason":"GENERATED_SCOPE_REQUIRED"}
    obs=observe_note(x,start,stop)
    if obs["state"]!="PROPOSAL":
        return x.copy(),obs
    y,receipt=render_note(x,obs["marks"],obs["pitch_rows"],obs["confidence"],target_hz,
                          editable=editable,protected=protected,independent_agreement=True,generated_dev=True)
    return y,dict(receipt,observation_agreement=obs["agreement"],calibration=obs["calibration"])
