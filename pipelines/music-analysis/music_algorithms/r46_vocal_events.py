"""E04 explicit generated event treatment with conservative consonant protection."""
import numpy as np
from . import vocal_production_l1 as dsp

CAPS={"sibilance":"vocal.dynamics.deess","plosive":"vocal.deplosive","breath":"vocal.breath.control"}
BANDS={"sibilance":(5000,9000),"plosive":(0,180),"breath":(2000,9000)}

def _energy(z,band):
    f=np.fft.rfftfreq(len(z),1/48000)
    p=np.abs(np.fft.rfft(z.astype(float)))**2
    return float(p[(f>=band[0])&(f<band[1])].sum())

def treat_generated(pcm,*,event,protected,clock_id,expected_sha256,authorize_event,gain_db=-6.,generated_dev=False):
    x=np.asarray(pcm)
    def no(reason,**kw):
        return x.copy(),dict(state="ABSTAIN",reason=reason,execution_authority=False,**kw)
    if generated_dev is not True:return no("GENERATED_SCOPE_REQUIRED")
    try:dsp.pcm(pcm)
    except (ValueError,TypeError):return no("GEOMETRY")
    if not isinstance(clock_id,str) or not 0<len(clock_id)<=256 or dsp.sha(x)!=expected_sha256:return no("SOURCE_OR_CLOCK")
    def span(v):
        return isinstance(v,(tuple,list)) and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=len(x)
    if not isinstance(event,dict) or set(event)!={"kind","support","annotation"} or not span(event["support"]):return no("EVENT_BINDING")
    if event["annotation"]!="EXPLICIT_GENERATED_EVENT":return no("UNKNOWN_ANNOTATION")
    kind=event["kind"]
    if not isinstance(kind,str) or kind not in CAPS:return no("PROTECTED_OR_UNKNOWN_CLASS")
    if not isinstance(protected,(tuple,list)) or not all(span(v) for v in protected):return no("PROTECTION_REQUIRED")
    a,b=event["support"]
    if b-a!=9600:return no("UNSUPPORTED_EVENT_DURATION")
    if any(a<j and i<b for i,j in protected):return no("PROTECTED")
    if not dsp.num(gain_db,-6,0):return no("GAIN")
    try:ok=callable(authorize_event) and authorize_event(dict(source_sha256=expected_sha256,clock_id=clock_id,kind=kind,support=(a,b),protected=tuple(tuple(v) for v in protected),gain_db=gain_db,scope="GENERATED_ONLY")) is True
    except Exception:ok=False
    if not ok:return no("AUTHORITY")
    if gain_db==0:return x.copy(),dict(state="NO_CHANGE",execution_authority=False)
    z=x[a:b].copy()
    # A broad-band breath and a sibilant may share spectral cues. Do not
    # promote an ambiguous signal even if the supplied label matches one cue.
    matched=[k for k,cap in CAPS.items() if dsp.classify(z,cap)]
    if matched!=[kind]:return no("EVENT_CLASS_CONFLICT",matched=matched)
    recipe=dict(gain_db=gain_db,event_frames=9600)
    local_binding=dsp.binding(z,CAPS[kind],recipe,"E04_GENERATED_EVENT")
    try:v,rr=dsp.render(z,CAPS[kind],recipe,authority_ref="E04_GENERATED_EVENT",authorize=lambda q:q==local_binding)
    except ValueError:return no("BACKEND_REFUSAL")
    if rr["run_status"]!="RENDERED":return no("NO_BACKEND_EDIT")
    y=x.copy();y[a:b]=v
    before,after=_energy(z,BANDS[kind]),_energy(v,BANDS[kind])
    if min(before,after)<=1e-12:return no("MEASUREMENT")
    reduction=float(10*np.log10(before/after))
    # Fourfold polyphase peak proxy (not certified true peak).
    if not .25<=reduction<=-gain_db+.5 or dsp.meter(y)>1:
        return no("FINAL_OUTPUT_GUARD",band_reduction_db=reduction)
    if y[a]!=x[a] or y[b-1]!=x[b-1] or y[:a].tobytes()!=x[:a].tobytes() or y[b:].tobytes()!=x[b:].tobytes():
        return no("BOUNDARY_OR_PROTECTION")
    return y,dict(state="RENDERED_GENERATED",kind=kind,support=[a,b],clock_id=clock_id,
                  input_sha256=expected_sha256,output_sha256=dsp.sha(y),band_reduction_db=reduction,
                  oversampled_peak=dsp.meter(y),execution_authority=False,phonetic_truth="NOT_ASSESSED")
