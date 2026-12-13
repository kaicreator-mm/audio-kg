"""Generated-only, strict monophonic score-to-waveform clock proposal.
No song identity, general transcription, real guide admission or render authority.
"""
import hashlib
import numpy as np
from .r45_midi_score import parse_smf

RATE=48000
HOP=480

def _no(reason,**kw):
    return dict(state="ABSTAIN",reason=reason,execution_authority=False,**kw)

def _notes(x):
    """Detect separated voiced regions in generated PCM, then estimate F0.
    Block energy finds regions; local sample threshold refines their edges. No gap fill.
    """
    n=len(x)//HOP
    rms=np.sqrt(np.mean(x[:n*HOP].astype(float).reshape(n,HOP)**2,axis=1))
    if not len(rms) or rms.max()<.02:
        return None
    active=rms>=max(.008,.12*float(rms.max()))
    edges=np.diff(np.r_[False,active,False].astype(int))
    starts=np.flatnonzero(edges==1)*HOP
    stops=np.flatnonzero(edges==-1)*HOP
    if not 4<=len(starts)<=128 or np.any(stops-starts<9600) or np.any(starts[1:]-stops[:-1]<960):
        return None
    rows=[]
    for a,b in zip(starts,stops):
        # Refine coarse edges only within one adjacent block. This threshold
        # applies to separated, clean generated notes; not acoustic onset truth.
        l,r=max(0,a-HOP),min(len(x),a+HOP)
        first=np.flatnonzero(np.abs(x[l:r])>=.008)
        l2,r2=max(0,b-HOP),min(len(x),b+HOP)
        last=np.flatnonzero(np.abs(x[l2:r2])>=.008)
        if not len(first) or not len(last):
            return None
        a,b=l+int(first[0]),l2+int(last[-1])+1
        if b-a<9600 or (rows and a-rows[-1][1]<960):
            return None
        f=[]
        for center in np.arange(a+2400,b-2400+1,2400):
            z=x[center-1920:center+1920].astype(float)
            spec=np.abs(np.fft.rfft((z-z.mean())*np.hanning(len(z)),n=16384))
            lo,hi=int(np.ceil(80*16384/RATE)),int(np.floor(1800*16384/RATE))
            k=lo+int(np.argmax(spec[lo:hi+1]))
            v=np.log(np.maximum(spec[k-1:k+2],1e-20))
            d=v[0]-2*v[1]+v[2]
            hz=(k+(.5*(v[0]-v[2])/d if abs(d)>1e-12 else 0))*RATE/16384
            if not 80<=hz<=600:
                return None
            f.append(69+12*np.log2(hz/440))
        if len(f)<2 or np.ptp(f)>.65:
            return None
        rows.append((int(a),int(b),float(np.median(f))))
    return rows

def align_generated(midi,pcm,*,track,channel,score_clock,audio_clock,expected_score_sha256,expected_audio_sha256,authorize_pair,score_role="score",audio_role="target",generated_dev=False):
    if generated_dev is not True:
        return _no("GENERATED_SCOPE_REQUIRED")
    if score_role!="score" or audio_role not in ("target","guide"):
        return _no("ROLE_BINDING")
    if not all(isinstance(v,str) and 0<len(v)<=256 for v in (score_clock,audio_clock)) or score_clock==audio_clock:
        return _no("CLOCK_BINDING")
    x=np.asarray(pcm)
    if x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 48000<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        return _no("PCM_GEOMETRY")
    try:
        score=parse_smf(midi)
    except (ValueError,TypeError):
        return _no("INVALID_SCORE")
    audio_sha=hashlib.sha256(x.tobytes()).hexdigest()
    if score.source_sha256!=expected_score_sha256 or audio_sha!=expected_audio_sha256:
        return _no("SOURCE_BINDING")
    try:
        allowed=callable(authorize_pair) and authorize_pair(score.source_sha256,audio_sha,score_clock,audio_clock,score_role,audio_role) is True
    except Exception:
        allowed=False
    if not allowed:
        return _no("PAIR_AUTHORITY_REQUIRED")
    if type(track) is not int or type(channel) is not int:
        return _no("EXPLICIT_VOICE_REQUIRED")
    if any(f in score.uninterpreted for f in ("pitch_bend_not_interpreted","pedal_or_channel_mode_not_interpreted")):
        return _no("UNINTERPRETED_SCORE_EXPRESSION")
    try:
        notes=[(n,a,b) for n,a,b in score.sample_notes(RATE) if n.track==track and n.channel==channel]
    except ValueError:
        return _no("INVALID_SCORE_GEOMETRY")
    if not 4<=len(notes)<=128 or len({n.pitch for n,_,_ in notes})<3 or any(a2<b for (_,a,b),(_,a2,b2) in zip(notes,notes[1:])):
        return _no("UNQUALIFIED_SCORE_VOICE")
    obs=_notes(x)
    if obs is None:
        return _no("UNQUALIFIED_AUDIO_OBSERVATION")
    if len(obs)!=len(notes):
        return _no("NOTE_COUNT_MISMATCH",score_notes=len(notes),audio_notes=len(obs))
    dif=np.array([p-n.pitch for (n,_,_),(_,_,p) in zip(notes,obs)])
    median=float(np.median(dif))
    if abs(median)>=.75 and np.max(np.abs(dif-median))<=.35 and abs(median-round(median))<=.35:
        return _no("TRANSPOSED_REFERENCE",semitones=int(round(median)))
    if np.max(np.abs(dif))>.35:
        return _no("PITCH_SEQUENCE_MISMATCH")
    # Fit a single affine mapping to all detected note starts AND ends.
    # Never warp individual wrong notes into apparent agreement.
    s=np.array([v for _,a,b in notes for v in (a,b)],dtype=float)
    t=np.array([v for a,b,_ in obs for v in (a,b)],dtype=float)
    scale,offset=np.linalg.lstsq(np.column_stack([s,np.ones(len(s))]),t,rcond=None)[0]
    err=float(np.max(np.abs(t-(s*scale+offset))))
    if not .85<=scale<=1.15 or not -4800<=offset<=48000 or err>1200:
        return _no("TIMING_VERSION_MISMATCH",max_residual_samples=err,scale=float(scale))
    return dict(state="CANDIDATE",score_sha256=score.source_sha256,audio_sha256=audio_sha,
        score_clock=score_clock,audio_clock=audio_clock,audio_role=audio_role,
        track=track,channel=channel,scale=float(scale),offset_samples=float(offset),
        max_residual_samples=err,notes=tuple((n.pitch,a,b,c,d) for (n,a,b),(c,d,_) in zip(notes,obs)),
        execution_authority=False,quality="NOT_ASSESSED")
