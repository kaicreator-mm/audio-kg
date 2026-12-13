"""R03P: narrow generated PCM control rendering; not a general vocal renderer.

Use R02P proposal and existing B01 observer. Variable phase integration is
a bounded successor to constant phase modulation, not PSOLA qualification.
Timing is a separate explicitly admitted legacy B03 arm, never rounded or
silently composed. Current exact scope/rights are caller obligations.
"""
import copy
import hashlib
import math
import numpy as np
from scipy.signal import hilbert
from music_algorithms import vocal_pitch_l1 as b01
from music_algorithms.vocal_local_timing import edit_local_timing
from r45_expression import extract, observe_generated, propose

SCOPE = "R45_R03P_GENERATED_MONOCOMPONENT_ONLY"
FADE = 2400


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def authorized(fn, binding):
    try:
        return callable(fn) and fn(copy.deepcopy(binding)) is True
    except Exception:
        return False


def protected_ok(protected, n, a, b):
    need(type(protected) in (tuple,list) and len(protected)<=32,"protected intervals")
    last=0
    for region in protected:
        need(type(region) in (list,tuple) and len(region)==2 and
             all(type(k) is int for k in region),"protected geometry")
        u,v=region
        need(last<=u<v<=n,"protected bounds/order")
        need(not (a<v and u<b),"protected overlap")
        last=v


def render_relative(pcm, guide, target, *, strength, target_clock, guide_clock,
                    protected=(), grant_ref=None, authorize_pair=None, authorize_render=None):
    b01.validate(pcm)
    x=pcm;pin=digest(x)
    def out(y,state,reason=None,**kw):
        return y,dict(state=state,reason=reason,scope=SCOPE,input_sha256=pin,
                      output_sha256=digest(y),frames=len(y),quality="NOT_ASSESSED",
                      true_peak="NOT_ASSESSED",production_adoption=False,**kw)
    def bypass(state,reason):
        return out(x.copy(),state,reason)
    try:
        need(target.source.source_sha256==pin and target.source.clock_id==target_clock,
             "stale target source/clock")
        a,b=target.source.start,target.source.stop
        need(target.source.frames==observe_generated(x,a,b),"target observations not exact")
        q=propose(guide,target,strength=strength,expected_guide_clock=guide_clock,
                  expected_target_clock=target_clock,authorize_pair=authorize_pair)
        if q["state"]!="CANDIDATE":
            return bypass(q["state"],q.get("reason","no candidate"))
        if q["onset_shift_samples"]!=0:
            return bypass("ABSTAIN","nonzero timing requires separately qualified map")
        u,v=q["target_support"];v+=1
        need(b-u>0 and a<=u<v<=b and v-u>=2*FADE+1,"local support")
        protected_ok(protected,len(x),u,v)
        binding=dict(scope=SCOPE,route="VARIABLE_PHASE_GAIN",grant_ref=grant_ref,
                     input_sha256=pin,guide_sha256=guide.source.source_sha256,
                     target_clock=target_clock,guide_clock=guide_clock,
                     protected=list(protected),proposal=q)
        if not isinstance(grant_ref,str) or not grant_ref or not authorized(authorize_render,binding):
            return bypass("BLOCKED","exact generated render grant unresolved")
        seg=x[a:b].astype(float);z=hilbert(seg);amp=abs(z)
        ph=np.unwrap(np.angle(z));f0=target.center_hz
        power=abs(np.fft.rfft(seg*np.hanning(len(seg))))**2
        f=np.fft.rfftfreq(len(seg),1/48000)
        outside=float(power[(f<.75*f0)|(f>1.25*f0)].sum()/max(power.sum(),1e-30))
        i,j=u-a,v-a;interior=amp[i:j]
        p05,mid,p95=np.percentile(interior,[5,50,95])
        if (mid<.03 or p05<.5*mid or p95>1.5*mid or outside>.01 or
                np.any(np.diff(ph[i:j])<=0)):
            return bypass("ABSTAIN","monocomponent applicability")
        t=np.arange(u,v)
        pitch=np.interp(t,q["sample_centers"],q["pitch_delta_cents"])
        level=np.interp(t,q["sample_centers"],q["level_delta_db"])
        ratio=2**(pitch/1200)
        # Integrate the desired local instantaneous-frequency difference.
        # Anchor phase at the beginning; smooth waveform return at the end.
        phase=ph[i:j]
        extra=np.r_[0.,np.cumsum(np.diff(phase)*((ratio[:-1]+ratio[1:])/2-1))]
        modified=interior*np.cos(phase+extra)*10**(level/20)
        w=np.ones(len(t));edge=.5-.5*np.cos(np.pi*np.arange(FADE)/(FADE-1))
        w[:FADE]=edge;w[-FADE:]=edge[::-1]
        y=x.copy();y[u:v]=((1-w)*x[u:v]+w*modified).astype("<f4")
        need(np.isfinite(y).all() and np.max(abs(y))<=1 and len(y)==len(x),"unsafe output")
        need(y[:u].tobytes()==x[:u].tobytes() and y[v:].tobytes()==x[v:].tobytes()
             and y[u]==x[u] and y[v-1]==x[v-1] and digest(x)==pin,"source/support")
        return out(y,"RENDERED_DEV_CANDIDATE",route="VARIABLE_PHASE_GAIN",
                   proposal=q,support=[u,v],fade_frames=FADE,
                   outside_band_power_ratio=outside,output_sample_peak=float(np.max(abs(y))),
                   time_map="IDENTITY",execution_authority=False)
    except (ValueError,TypeError,AttributeError,KeyError,IndexError,OverflowError) as e:
        return bypass("ROLLED_BACK",str(e))


def render_timing(pcm, *, expected_sha256, clock_id, start, stop, anchor, shift,
                  protected=(), grant_ref=None, authorize_render=None):
    """Separate existing B03 arm. Nominal map, not acoustic event truth."""
    b01.validate(pcm);x=pcm;pin=digest(x)
    def out(y,state,reason=None,**kw):
        return y,dict(state=state,reason=reason,scope=SCOPE,input_sha256=pin,
                      output_sha256=digest(y),frames=len(y),quality="NOT_ASSESSED",
                      production_adoption=False,execution_authority=False,**kw)
    def bypass(state,reason):return out(x.copy(),state,reason,time_map="IDENTITY")
    try:
        need(expected_sha256==pin and isinstance(clock_id,str) and bool(clock_id),"stale source/clock")
        need(all(type(k) is int for k in (start,stop,anchor,shift)) and
             0<=start<anchor<stop<=len(x),"timing geometry")
        if shift==0:return bypass("NO_CHANGE","neutral timing")
        if abs(shift)!=1920:return bypass("ABSTAIN","unsupported B03 shift; not rounded")
        protected_ok(protected,len(x),start,stop)
        binding=dict(scope=SCOPE,route="B03_LOCAL_WSOLA",input_sha256=pin,clock_id=clock_id,
                     grant_ref=grant_ref,start=start,stop=stop,anchor=anchor,shift=shift,
                     protected=list(protected))
        if not isinstance(grant_ref,str) or not grant_ref or not authorized(authorize_render,binding):
            return bypass("BLOCKED","exact generated timing grant unresolved")
        y,q=edit_local_timing(x,anchor,anchor+shift,start,stop,explicit_dev=True)
        need(q["input_sha256"]==pin and q["output_sha256"]==digest(y) and len(y)==len(x)
             and digest(x)==pin and y[:start].tobytes()==x[:start].tobytes()
             and y[stop:].tobytes()==x[stop:].tobytes()
             and y[start]==x[start] and y[stop-1]==x[stop-1],"timing lineage/support")
        return out(y,"RENDERED_DEV_CANDIDATE",route="B03_LOCAL_WSOLA",receipt=q,
                   time_map=dict(kind="NOMINAL_PIECEWISE_LINEAR",
                   source_anchors=q["source_anchors"],output_anchors=q["target_anchors"],
                   old_clock=clock_id,output_sha256=digest(y),acoustic_event_truth="NOT_ASSESSED"),
                   output_sample_peak=float(np.max(abs(y))))
    except (ValueError,TypeError,KeyError,IndexError,OverflowError) as e:
        return bypass("ROLLED_BACK",str(e))
