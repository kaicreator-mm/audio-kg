"""Source-free bounded editing and observation candidates; not an active ACU."""
from dataclasses import dataclass
import numpy as np
from scipy import signal
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x, stereo=False):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or (x.ndim!=2 or x.shape[1]!=2 if stereo else x.ndim!=1) or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(np.abs(x))>1: raise ValueError('finite normalized float32 48k .25–10s, expected channel geometry')
    return x

def _num(v,lo,hi):
    if isinstance(v,(bool,np.bool_)) or not isinstance(v,(int,float,np.integer,np.floating)) or not np.isfinite(v) or not lo<=v<=hi: raise ValueError('parameter bounds')
    return float(v)

def _copy(x,status,reason,**d):return Result(x.copy(),status,reason,d)
def _finish(x,y,**d):
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE',**d)
    return Result(y.astype(np.float32),'RENDERED','OK',d)

def octave_path(x, candidates_hz, confidence, hop=480, jump_penalty=.4):
    """Read-only bounded continuity DP on explicit F0 hypotheses; gaps break paths.
    Confidence is caller evidence, not calibrated probability. No inferred score truth."""
    x=_audio(x); jump_penalty=_num(jump_penalty,0,2)
    if type(hop) is not int or not 120<=hop<=960:raise ValueError('hop')
    h=np.asarray(candidates_hz); c=np.asarray(confidence)
    if h.dtype.kind not in 'fiu' or c.dtype.kind not in 'fiu' or h.shape!=c.shape or h.ndim!=2 or h.shape[0]!=len(x)//hop or not 2<=h.shape[1]<=4 or not np.isfinite(h).all() or not np.isfinite(c).all() or np.any((h!=0)&((h<70)|(h>1200))) or np.any((c<0)|(c>1)):raise ValueError('hypothesis geometry')
    ok=(h>0)&(c>=.5); logs=np.log2(np.maximum(h,1)); out=np.zeros(len(h)); back=np.zeros(h.shape,np.int8)
    # Gaps reset continuity; bounded state count. Unavailable candidates cannot win.
    active=ok.any(axis=1); bounds=np.r_[0,np.flatnonzero(active[1:]!=active[:-1])+1,len(h)]
    for a,b in zip(bounds[:-1],bounds[1:]):
        if not active[a]:continue
        cost=np.where(ok[a],-c[a],np.inf)
        for i in range(a+1,b):
            transition=cost[:,None]+jump_penalty*np.abs(logs[i-1,:,None]-logs[i,None,:]); parent=np.argmin(transition,axis=0); back[i]=parent; cost=np.where(ok[i],transition[parent,np.arange(h.shape[1])]-c[i],np.inf)
        j=int(np.argmin(cost))
        for i in range(b-1,a-1,-1):out[i]=h[i,j];j=int(back[i,j])
    return _copy(x,'OBSERVED','CONTINUITY_PATH',hz=out.tolist(),unassigned=int((out==0).sum()),hop=hop)

def crossfade_remove(x, spans, fade_frames=480):
    """Explicit disjoint deletion spans [a,b), raised-cosine complementary overlap of
    pre-span tail with post-span head. Removes b-a+fade frames per edit.
    Output coordinates are changed; caller owns span truth. No implicit detection."""
    x=_audio(x)
    if type(fade_frames) is not int or not 48<=fade_frames<=2400 or not isinstance(spans,(list,tuple)) or not 1<=len(spans)<=32:raise ValueError('edit count/fade')
    prev=0
    for s in spans:
        if not isinstance(s,(tuple,list)) or len(s)!=2 or any(type(v) is not int for v in s):raise ValueError('span')
        a,b=s
        if not prev+fade_frames<=a<b<=len(x)-fade_frames:raise ValueError('disjoint support with context')
        prev=b+fade_frames
    n=len(x)-sum(b-a+fade_frames for a,b in spans)
    if n<12000:return _copy(x,'ABSTAIN','OUTPUT_TOO_SHORT')
    # Complementary raised cosine avoids coherent amplitude increase. One allocation.
    w=.5-.5*np.cos(np.linspace(0,np.pi,fade_frames));parts=[]; cursor=0; removed=0; edits=[]
    for a,b in spans:
        parts.append(x[cursor:a-fade_frames]); parts.append((x[a-fade_frames:a]*(1-w)+x[b:b+fade_frames]*w).astype(np.float32))
        edits.append({'input_support':[a-fade_frames,b+fade_frames],'output_overlap':[a-fade_frames-removed,a-removed],'removed':b-a+fade_frames})
        cursor=b+fade_frames;removed+=b-a+fade_frames
    parts.append(x[cursor:]);y=np.concatenate(parts)
    assert len(y)==n
    return _finish(x,y,edits=edits,output_frames=n)

def stereo_balance(x, max_cut_db=6., tolerance_db=.25):
    """Attenuate louder channel toward equal whole-span RMS; no boost, no source separation."""
    x=_audio(x,True);max_cut_db=_num(max_cut_db,0,12);tolerance_db=_num(tolerance_db,0,1)
    rms=np.sqrt(np.mean(x.astype(float)**2,axis=0))
    if np.min(rms)<1e-5:return _copy(x,'ABSTAIN','SILENT_CHANNEL')
    diff=20*np.log10(rms[0]/rms[1]); cut=min(max_cut_db,max(0.,abs(diff)-tolerance_db))
    if cut==0:return _copy(x,'IDENTITY','NEUTRAL')
    g=np.ones(2);g[0 if diff>0 else 1]=10**(-cut/20)
    return _finish(x,x.astype(float)*g,cut_db=float(cut),input_difference_db=float(diff),output_difference_db=float(diff+20*np.log10(g[0]/g[1])))

def soft_saturate(x, drive_db=6., oversample=4):
    """Tanh soft saturation, small-signal unity slope, optional polyphase antialias route.
    Intentional nonlinear coloration, not a compressor or certified peak limiter."""
    x=_audio(x);drive_db=_num(drive_db,0,18)
    if type(oversample) is not int or oversample not in (1,2,4):raise ValueError('oversample')
    if drive_db==0:return _copy(x,'IDENTITY','NEUTRAL')
    gain=10**(drive_db/20);z=x.astype(float)
    if oversample>1:z=signal.resample_poly(z,oversample,1,window=('kaiser',8.),padtype='line')
    y=np.tanh(gain*z)/gain
    if oversample>1:y=signal.resample_poly(y,1,oversample,window=('kaiser',8.),padtype='line')
    return _finish(x,y[:len(x)],oversample=oversample,drive_db=drive_db)

def narrowband_notch(x, frequencies_hz, q=30.):
    """Causal SOS cascade at caller-known interference frequencies, not a hum detector."""
    x=_audio(x);q=_num(q,10,100)
    if not isinstance(frequencies_hz,(list,tuple)) or not 1<=len(frequencies_hz)<=8:raise ValueError('frequency count')
    fs=[_num(v,50,12000) for v in frequencies_hz]
    if any(b-a<5 for a,b in zip(fs,fs[1:])):raise ValueError('sorted separated frequencies')
    sections=np.vstack([signal.tf2sos(*signal.iirnotch(f,q,fs=SR)) for f in fs]);y=signal.sosfilt(sections,x.astype(float))
    return _finish(x,y,frequencies_hz=fs,q=q)
