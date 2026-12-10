"""One bounded D02 composition candidate; not a production scheduler.
Rights and actual provenance admission are caller obligations.
"""
import hashlib
import numpy as np
from .vocal_production_dsp import _pcm,render_vocal,CEILING
from .vocal_audio_repair import repair_clicks
from .vocal_dry_stem_restore import cancel_reflections

RECIPE=("click","reflection","vocal")
REFLECTIONS=((960,.25),(2400,-.12))
VOCAL=("highpass","compressor","deesser","limiter")
def digest(x):return hashlib.sha256(x.tobytes()).hexdigest()
def fixed_runs(n):
    if n<100000:raise ValueError("bounded fixture length")
    return [[int(k),int(k)+3] for k in np.linspace(48000,n-48000,12,dtype=int)]

def execute(pcm, *, expected_input_sha256=None, recipe=None, click_runs=None, explicit_dev=False):
    x=_pcm(pcm); pin=digest(x)
    def bypass(state,reason=None):
        return x.copy(),None,dict(state=state,publishable_candidate=False,input_sha256=pin,output_sha256=pin,frames=len(x),time_map="IDENTITY",reason=reason,stages=[])
    if explicit_dev is not True or recipe is None:return bypass("NO_CHANGE")
    if type(recipe) not in (list,tuple) or tuple(recipe)!=RECIPE or expected_input_sha256!=pin:
        return bypass("REJECTED","unsupported recipe or stale input")
    try:
        if click_runs!=fixed_runs(len(x)):raise ValueError("unqualified click mask")
        stages=[];y=x.copy()
        def stage(name,func,**kwargs):
            nonlocal y
            before=digest(y);v,q=func(y,**kwargs);v=_pcm(v);after=digest(v)
            if len(v)!=len(x) or q["input_sha256"]!=before or q["output_sha256"]!=after:raise ValueError("stage receipt or geometry")
            stages.append(dict(stage=name,input_sha256=before,output_sha256=after,receipt=q))
            y=v
        stage("click",repair_clicks,runs=click_runs,explicit_dev=True)
        if stages[-1]["receipt"]["skipped_samples"]!=0:raise ValueError("incomplete click repair")
        stage("reflection",cancel_reflections,reflections=REFLECTIONS,explicit_dev=True)
        prefix=y.copy()
        stage("vocal",render_vocal,recipe=VOCAL,explicit_dev=True)
        if float(np.max(abs(y)))>CEILING:raise ValueError("sample ceiling")
        if digest(x)!=pin:raise RuntimeError("source mutation")
        return y,prefix,dict(state="RENDERED_DEV_CANDIDATE",publishable_candidate=False,input_sha256=pin,output_sha256=digest(y),repair_prefix_sha256=digest(prefix),frames=len(x),time_map="IDENTITY",stages=stages,production_adoption=False)
    except Exception as e:
        return bypass("ROLLED_BACK",type(e).__name__+": "+str(e))
