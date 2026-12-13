"""Actual generated PCM observation + analytic feature/control tests."""
import hashlib,json,math,resource,time
from dataclasses import replace
import numpy as np
from r45_expression import *


def note(role,base,depth=0,level_depth=0,start=4800,duration=48000,offset=0,
         family=None,alignment="pair1",phase=0):
    # Analytic F0 and RMS at explicit aligned note-local centers.
    frames=[]
    for i in range(1,20):
        u=i/20
        shape=math.sin(2*math.pi*u+phase)
        frames.append((start+round(duration*u),base*2**(depth*shape/1200),
                       .2*10**(level_depth*shape/20)))
    return NoteObservation(role,hashlib.sha256((role+str(base)+str(depth)).encode()).hexdigest(),
                           role+"clock",family or role+"family",alignment,start,start+duration,start-offset,tuple(frames))


def run():
    start=time.monotonic();cases=[];metrics={}
    def check(name,fn):
        assert fn(),name;cases.append(name)
    def rejects(fn):
        try:fn()
        except ValueError:return True
        return False
    def plan(g,t,**kw):
        return propose(g,t,strength=kw.get("strength",1),
            expected_guide_clock=kw.get("gc","guideclock"),expected_target_clock=kw.get("tc","targetclock"),
            authorize_pair=kw.get("auth",lambda *_:True))
    g=extract(note("guide",300,30,3,offset=960))
    t=extract(note("target",200,0,0,duration=60000))
    q=plan(g,t)
    check("relative_pitch_level_and_timing",lambda:q["state"]=="CANDIDATE" and abs(q["target_center_hz"]-200)<1e-9 and abs(q["onset_shift_samples"]-1200)==0 and 28<max(q["pitch_delta_cents"])<=30.01 and 2.8<max(q["level_delta_db"])<=3.01)
    check("center_preserved",lambda:abs(np.median(q["pitch_delta_cents"]))<1e-10 and abs(np.median(q["level_delta_db"]))<1e-10)
    check("target_geometry_and_no_execution",lambda:q["sample_centers"][0]==t.source.frames[0][0] and q["sample_centers"][-1]==t.source.frames[-1][0] and not q["execution_authority"])
    check("half_strength",lambda:np.allclose(plan(g,t,strength=.5)["pitch_delta_cents"],np.array(q["pitch_delta_cents"])*.5) and plan(g,t,strength=.5)["onset_shift_samples"]==600)
    check("neutral",lambda:plan(g,t,strength=0)["state"]=="NO_CHANGE")
    check("absolute_pitch_not_copied",lambda:plan(extract(note("guide",300)),t)["state"]=="NO_CHANGE")
    check("unknown_authority",lambda:plan(g,t,auth=None)["state"]=="BLOCKED")
    check("wrong_clock",lambda:rejects(lambda:plan(g,t,gc="wrong")))
    check("wrong_role",lambda:rejects(lambda:plan(t,g,gc="targetclock",tc="guideclock")))
    check("wrong_alignment",lambda:rejects(lambda:plan(extract(note("guide",300,alignment="other")),t)))
    check("same_source_alias",lambda:rejects(lambda:plan(extract(replace(g.source,source_sha256=t.source.source_sha256)),t)))
    check("descriptor_tampering",lambda:rejects(lambda:plan(replace(g,pitch_cents=(0.,)*21),t)))
    check("negative_strength",lambda:rejects(lambda:plan(g,t,strength=-1)))
    check("pitch_budget",lambda:plan(extract(note("guide",300,80)),t)["state"]=="ABSTAIN")
    check("level_budget",lambda:plan(extract(note("guide",300,0,10)),t)["state"]=="ABSTAIN")
    check("timing_budget",lambda:plan(extract(note("guide",300,0,0,offset=4000)),t)["state"]=="ABSTAIN")
    check("insufficient_frames",lambda:rejects(lambda:extract(replace(g.source,frames=g.source.frames[:6]))))
    check("gap_refusal",lambda:rejects(lambda:extract(replace(g.source,frames=g.source.frames[:7]+g.source.frames[12:]))))
    check("missing_edge_support",lambda:rejects(lambda:extract(replace(g.source,frames=g.source.frames[4:]))))
    check("nonmonotonic",lambda:rejects(lambda:extract(replace(g.source,frames=tuple(reversed(g.source.frames))))))
    z=list(g.source.frames);z[3]=(z[3][0],float("nan"),z[3][2])
    check("invalid_f0",lambda:rejects(lambda:extract(replace(g.source,frames=tuple(z)))))
    z=list(g.source.frames);z[3]=(z[3][0],z[3][1],0.)
    check("unvoiced_level",lambda:rejects(lambda:extract(replace(g.source,frames=tuple(z)))))
    check("unstable_pitch",lambda:rejects(lambda:extract(note("guide",300,150))))
    # Actual generated mono waveform: time-varying analytic F0 and amplitude.
    n=96000;k=np.arange(n);u=k/n
    known_f=300*2**(22*np.sin(2*np.pi*u)/1200)
    amp=.25*10**(2*np.sin(2*np.pi*u)/20)
    pcm=(amp*np.sin(2*np.pi*np.cumsum(known_f)/48000)).astype("<f4")
    raw=digest(pcm);rows=observe_generated(pcm,0,n)
    actual=extract(NoteObservation("guide",raw,"guideclock","generated","pair1",0,n,0,rows))
    idx=np.array([r[0] for r in rows]);f=np.array([r[1] for r in rows])
    err=float(np.sqrt(np.mean((1200*np.log2(f/known_f[idx]))**2)))
    metrics.update(actual_observation_frames=len(rows),f0_rmse_cents=err,guide_pitch_span=float(np.ptp(actual.pitch_cents)),
                   guide_level_span_db=float(np.ptp(actual.level_db)),pcm_sha256=raw)
    check("actual_b01_generated_f0",lambda:err<1 and 35<np.ptp(actual.pitch_cents)<47)
    check("actual_rms_relative_envelope",lambda:3<np.ptp(actual.level_db)<4.5)
    check("actual_relative_proposal",lambda:plan(actual,t)["state"]=="CANDIDATE")
    check("generated_pcm_immutable",lambda:digest(pcm)==raw)
    check("silence_refused",lambda:rejects(lambda:observe_generated(np.zeros(n,dtype="<f4"),0,n)))
    print(json.dumps(dict(result="PASS",case_count=len(cases),cases=cases,metrics=metrics,
          numpy=np.__version__,scope="generated PCM and analytic observations only",
          actual_reference_transfers=0,quality="NOT_ASSESSED",gpu=0,
          wall_seconds=time.monotonic()-start,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),sort_keys=True))

if __name__=="__main__":run()
