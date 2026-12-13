"""E03 generated-only route comparison and final-output gate."""
import shutil
import subprocess
import numpy as np
from scipy.signal import resample_poly
from .r46_pitch_adaptive import render_adaptive, _measure

def final_guard(x,y,support,protected=()):
    if y.shape!=x.shape or y.dtype!=x.dtype or not np.isfinite(y).all():
        return {"state":"ABSTAIN","reason":"GEOMETRY"}
    a,b=support
    if not 0<=a<b<=len(x) or x[:a].tobytes()!=y[:a].tobytes() or x[b:].tobytes()!=y[b:].tobytes():
        return {"state":"ABSTAIN","reason":"OUTSIDE_SUPPORT"}
    if any(x[i:j].tobytes()!=y[i:j].tobytes() for i,j in protected):
        return {"state":"ABSTAIN","reason":"PROTECTED_CHANGED"}
    # Oversampled peak proxy, not certified ITU true-peak metering.
    peak=float(np.max(np.abs(resample_poly(y.astype(float),4,1))))
    if peak>1:
        return {"state":"ABSTAIN","reason":"OVERSAMPLED_PEAK","peak4x":peak}
    # Include boundary-crossing frames and final crossfade, not raw candidate.
    starts=range(max(0,a-1024),min(len(x)-2048,b)+1,512)
    errors=[_measure(x[i:i+2048],y[i:i+2048]) for i in starts
            if np.sqrt(np.mean(x[i:i+2048].astype(float)**2))>.005]
    if not errors or max(errors)>4:
        return {"state":"ABSTAIN","reason":"FINAL_ENVELOPE","max_shape_db":max(errors,default=None)}
    return {"state":"PASS","peak4x":peak,"max_shape_db":max(errors),"frames_checked":len(errors)}

def compare_generated(pcm,start,stop,target_hz,*,editable,protected=(),strength=1.,generated_dev=False):
    x=np.asarray(pcm)
    y,r=render_adaptive(x,start,stop,target_hz,editable=editable,protected=protected,strength=strength,generated_dev=generated_dev)
    if r["state"]!="RENDERED_GENERATED":
        return y,r
    a,b=r["support"]
    gate=final_guard(x,y,(a,b),protected)
    if gate["state"]!="PASS":
        return x.copy(),{"state":"ABSTAIN","reason":"PRIMARY_FINAL_GUARD","primary_guard":gate}
    receipt={"state":"RENDERED_GENERATED","selected":"FRACTIONAL_PSOLA","primary":r,"primary_guard":gate}
    # Challenger only: no silent trim/pad, no auto promotion on proxy alone.
    exe=shutil.which("ffmpeg")
    if not exe:
        receipt["challenger"]={"state":"UNAVAILABLE","reason":"FFMPEG_NOT_INSTALLED"}
        return y,receipt
    ratio=2**(r["shift_cents"]/1200)
    try:
        proc=subprocess.run([exe,"-nostdin","-v","error","-threads","1","-filter_threads","1","-f","f32le","-ar","48000","-ac","1","-i","pipe:0","-af",f"rubberband=tempo=1:pitch={ratio:.12g}:formant=preserved:pitchq=quality","-f","f32le","-ar","48000","-ac","1","pipe:1"],input=x[a:b].tobytes(),capture_output=True,timeout=20)
    except (OSError,subprocess.TimeoutExpired):
        receipt["challenger"]={"state":"ABSTAIN","reason":"PROCESS_FAILURE"}
        return y,receipt
    if proc.returncode or len(proc.stdout)%4:
        receipt["challenger"]={"state":"ABSTAIN","reason":"FILTER_FAILURE","exit":proc.returncode}
        return y,receipt
    z=np.frombuffer(proc.stdout,dtype="<f4")
    if len(z)!=b-a:
        receipt["challenger"]={"state":"ABSTAIN","reason":"EXACT_LENGTH_MISMATCH","input_frames":b-a,"output_frames":len(z)}
        return y,receipt
    n=b-a;fade=min(960,n//4)
    g=np.ones(n);edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
    g[:fade]=edge;g[-fade:]=edge[::-1]
    candidate=x.copy();candidate[a:b]=((1-g)*x[a:b]+g*z).astype("<f4")
    cg=final_guard(x,candidate,(a,b),protected)
    receipt["challenger"]={"state":"COMPARISON_ONLY" if cg["state"]=="PASS" else "ABSTAIN","guard":cg,"input_frames":n,"output_frames":len(z),"formant":"FILTER_OPTION_NOT_QUALIFICATION"}
    return y,receipt
