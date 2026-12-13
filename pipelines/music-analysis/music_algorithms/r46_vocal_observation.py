"""E01 paired generated observation: no separator or edit authority."""
import hashlib
import numpy as np
from .separation import si_sdr
from .r46_pitch_observe import _frame_pitch

RATE=48000

def _pcm(x):
    return isinstance(x,np.ndarray) and x.dtype==np.dtype("<f4") and x.ndim==1 and 4800<=len(x)<=1440000 and np.isfinite(x).all() and np.max(np.abs(x))<=1

def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()

def _projection(x,y):
    d=float(y@y)
    return float(x@y)/d if d>1e-12 else None

def observe_paired(mix,vocal,other,*,clock_id,expected_hashes,clean_pair=None,generated_dev=False):
    """Aligned supplied separator stems, with optional generated clean truth.
    Mixture consistency is not source purity. Never infer a singer from agreement.
    """
    def refuse(reason):
        return dict(state="ABSTAIN",reason=reason,execution_authority=False)
    if generated_dev is not True:
        return refuse("GENERATED_SCOPE_REQUIRED")
    if not isinstance(clock_id,str) or not 0<len(clock_id)<=256:
        return refuse("CLOCK_REQUIRED")
    if not all(_pcm(x) for x in (mix,vocal,other)) or not mix.shape==vocal.shape==other.shape:
        return refuse("NATIVE_GEOMETRY")
    actual=tuple(digest(x) for x in (mix,vocal,other))
    if not isinstance(expected_hashes,(list,tuple)) or tuple(expected_hashes)!=actual:
        return refuse("SOURCE_BINDING")
    m,v,o=(x.astype(float) for x in (mix,vocal,other))
    energy=float(m@m)
    if energy<=1e-12:
        return refuse("SILENT_MIX")
    closure=float(np.sum((m-v-o)**2)/energy)
    if closure>1e-4:
        return refuse("MIXTURE_RESIDUAL")
    truth=None
    if clean_pair is not None:
        if not isinstance(clean_pair,(list,tuple)) or len(clean_pair)!=2 or not all(_pcm(x) and x.shape==mix.shape for x in clean_pair):
            return refuse("REFERENCE_GEOMETRY")
        a,b=(x.astype(float) for x in clean_pair)
        if np.sum((m-a-b)**2)>1e-10*energy:
            return refuse("REFERENCE_CLOSURE")
        # Joint projection, only if distinct clean reference components.
        A=np.column_stack([a,b])
        gram=A.T@A
        if min(np.diag(gram))<=1e-12 or np.linalg.cond(gram)>100:
            return refuse("REFERENCE_NOT_IDENTIFIABLE")
        coef=np.linalg.lstsq(A,v,rcond=None)[0]
        truth=dict(vocal_gain=float(coef[0]),accompaniment_gain=float(coef[1]),
                   si_sdr=si_sdr(a[:,None],v[:,None]),reference_hashes=tuple(digest(x) for x in clean_pair))
    frames=[]
    for k in range(960,len(v)-959,960):
        vf=v[k-960:k+960];of=o[k-960:k+960]
        p=_frame_pitch(vf);q=_frame_pitch(of)
        # A simultaneous matching periodic component in both stems is ambiguous.
        # Even if clean truth supplied, do not declare an edit-safe F0.
        r=_projection(vf,of)
        shared=abs(float(vf@of))/max(1e-20,float(np.linalg.norm(vf)*np.linalg.norm(of)))
        state="UNKNOWN_F0" if p is None else "OBSERVED_UNQUALIFIED"
        reason="NO_CONSENSUS" if p is None else "NOT_INDEPENDENT_VOCAL_TRUTH"
        if p is not None and q is not None and abs(1200*np.log2(p[0]/q[0]))<45 and shared>.25:
            state,reason="AMBIGUOUS_SHARED_PERIODICITY","POSSIBLE_BLEED_OR_UNISON"
        frames.append(dict(sample=k,state=state,reason=reason,
            f0_hz=float(p[0]) if state=="OBSERVED_UNQUALIFIED" else None,
            cross_stem_coherence_proxy=shared,other_projection=r))
    return dict(state="OBSERVATION",clock_id=clock_id,rate=RATE,frames=len(mix),source_hashes=actual,
                reconstruction_residual=closure,reference_metrics=truth,
                reference_state="GENERATED_PAIR" if truth is not None else "UNKNOWN",
                pitch_frames=frames,execution_authority=False,quality="NOT_ASSESSED")
