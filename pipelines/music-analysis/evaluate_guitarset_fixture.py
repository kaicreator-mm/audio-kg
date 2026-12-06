"""Fail-closed reference admission for the mirdata GuitarSet test fixture.
The pinned audio was found to contain only +/-1 PCM16 LSB. Never treat
its retained annotations as corresponding musical truth. Preserve the
original failed attempted comparison separately, as invalid evidence.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import wave
import numpy as np
from music_algorithms import resampling, vocal_frames, vocal_contour

PINS = {
    "audio.wav":"8fb010be133e006d39d665eee964f6ffc39fc2379947ca8f3c9f1870f04076d3",
    "reference.jams":"fb90256121cb34be5b7f7f3f3865b50ad318a4b771bf18798001927e33c58c64",
}

def evaluate(root):
    root=Path(root)
    for name,sha in PINS.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=sha:
            raise ValueError("fixture digest")
    with wave.open(str(root/"audio.wav"),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())!=(1,2,44100,88200):
            raise ValueError("fixture geometry")
        x=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype("<f4")/32768.
    if float(np.max(np.abs(x))) <= 1/32768:
        return dict(scope="test fixture, not a musical recording", status="INVALID_REFERENCE",
                    reason="PCM16_ONLY_ONE_QUANTIZATION_LEVEL", reference_quality="NOT_ASSESSED",
                    acceptedClaims=0)
    annotations=json.loads((root/"reference.jams").read_text())["annotations"]
    p=[a["data"] for a in annotations if a["namespace"]=="pitch_contour" and a["data"]["time"]]
    if len(p)!=1:raise ValueError("monophonic reference expected")
    times=np.array(p[0]["time"]); freq=np.array([v["frequency"] for v in p[0]["value"]])
    if not (len(times)==160 and np.all(np.diff(times)>0) and all(v["voiced"] for v in p[0]["value"])):
        raise ValueError("reference geometry")
    pcm,_=resampling.resample_pcm(x[:,None],44100,16000)
    rows,descriptors,pv,dv=vocal_frames.observe(pcm,16000)
    report=vocal_contour.summarize(rows)
    errors=[];matched=missed=outside=outside_candidate=0
    observations=[]
    for row in rows:
        for fr in row["frames"]:
            center=(fr["start_frame"]+fr["end_frame"])/2/16000
            k=int(np.argmin(abs(times-center)))
            # Nearest reference timestamp within 10ms. Outside annotated
            # voiced contour is unscored, not assumed to be true silence.
            ref=float(freq[k]) if abs(times[k]-center)<=.010 else None
            hz=fr["f0_hz"]
            err=None
            if ref is not None:
                if hz is None:missed+=1
                else:
                    matched+=1
                    err=1200*math.log2(hz/ref)
                    errors.append(abs(err))
            else:
                outside+=1
                outside_candidate+=int(hz is not None)
            observations.append(dict(center_seconds=center,reference_hz=ref,candidate_hz=hz,error_cents=err))
    notes=[]
    for n in report["notes"]:
        lo,hi=vocal_frames.native_support(n["interval"],0,len(x),44100)
        notes.append(dict(midi=n["midi"],native_interval=[lo,hi],frame_count=n["frame_count"]))
    return dict(scope="instrument-only fixture; no human vocal or natural-song qualification",
                source="GuitarSet 03_BN3-119-G_solo, mirdata trimmed fixture",
                observed_frames=len(observations),reference_voiced_frames=matched+missed,
                matched=matched,missed=missed,within_50_cents=sum(v<=50 for v in errors),
                median_absolute_cents=float(np.median(errors)) if errors else None,
                outside_reference=outside,outside_reference_candidates=outside_candidate,
                window_pitch_valid=pv.tolist(),window_descriptor_valid=dv.tolist(),
                notes=notes,frame_observations=observations,acceptedClaims=0)

if __name__=="__main__":
    print(json.dumps(evaluate(sys.argv[1]),allow_nan=False,sort_keys=True))
