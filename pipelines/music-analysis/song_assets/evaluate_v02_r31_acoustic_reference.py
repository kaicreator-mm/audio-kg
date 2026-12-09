"""Run existing source replay once; measure mixture and envelope diagnostics."""
import argparse
import hashlib
import pathlib
import numpy as np
from evaluate_v02_r31_mixture_consistency import evaluate
from music_algorithms.resampling import resample_pcm
from music_algorithms.vocal_swift_f0 import SwiftPitch, MODEL_SHA256
from v02_r31_reference_observer import measure

def role_observer(model, *, augment=None):
    def observe(c,s,v,o):
        a,b=c["native_frames"];rate,rem=divmod(b-a,8)
        if rem or not 8000<=rate<=192000:raise ValueError("native clip clock")
        result=[]
        for name,pcm in (("vocals",v),("residual",o)):
            y,recipe=resample_pcm(pcm.mean(axis=1,keepdims=True),44100,16000)
            y=y[:,0];scale=max(1.,float(np.max(abs(y))));y=(y/scale).astype("<f4")
            if len(y)!=128000:raise ValueError("role resample geometry")
            pitch=model.infer(y)
            if pitch["sample_rate"]!=16000 or pitch["model_sha256"]!=MODEL_SHA256:raise ValueError("pitch model binding")
            q=measure(y,pitch["rows"])
            if augment is not None: q=augment(c,name,y,q)
            result.append(dict(role="estimated_"+name,source_sha256=c["source_sha256"],role_sha256=s[name+"_sha256"],pcm_sha256=hashlib.sha256(y.tobytes()).hexdigest(),scale_divisor=scale,native_clip_frames=[a,b],native_rate=rate,relative_mapping="native_start + relative_sample * native_rate / 16000; exact rational nominal time; not filter dependency support",resample=recipe,pitch_model_sha256=MODEL_SHA256,pitch_threshold=0.5,pitch_rows=len(pitch["rows"]),analysis=q))
        return result
    return observe

def run(w,out):
    # existing source replay validates source/decoder/model/role bytes, cleans scratch
    evaluate(w,out,role_observer=role_observer(SwiftPitch()))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
