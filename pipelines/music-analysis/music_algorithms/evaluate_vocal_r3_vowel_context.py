"""Actual balanced sustained-vowel DEV recording evaluation, no provider calls."""
import argparse,hashlib,json,pathlib,math,collections,time
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from .vocal_swift_f0 import SwiftPitch
from .vocal_vowel_context import features,cross_singer,LABELS
SINGERS=("f7","f8","f9","m7","m8","m9")
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def run(d,manifest_sha):
    b=(d/"manifest.json").read_bytes()
    if sha(b)!=manifest_sha:raise ValueError("manifest pin")
    j=json.loads(b);members=j["members"]
    assert len(members)==30 and {(r["singer"],r["vowel"]) for r in members}=={(s,v) for s in SINGERS for v in LABELS}
    m=SwiftPitch();rows=[]
    for q in members:
        path=d/q["id"]/"audio.wav";h=q["members"]["audio"]["sha256"]
        assert sha(path.read_bytes())==h and q["id"]==q["singer"]+"_long_straight_"+q["vowel"] and q["split"]=="dev"
        sr,x=wavfile.read(path);assert x.dtype==np.int16
        x=x.astype(np.float32)/32768.
        if x.ndim==2:x=x.mean(axis=1)
        g=math.gcd(sr,16000);y=resample_poly(x,16000//g,sr//g).astype(np.float32);y=y/max(1.,float(np.max(abs(y))))
        pitch=m.infer(y)["rows"];valid={t:h for t,h in pitch if 65<=h<=1200}
        st=max(range(0,len(y)-16000+1,256),key=lambda t:sum(t<=k<t+16000 for k in valid))
        support=sum(st<=k<st+16000 for k in valid);assert support>=40
        fs=[];centers=[]
        for t in range(st+1024,st+16000-1024+1,1024):
            if t not in valid:continue
            v=features(y[t-1024:t+1024],valid[t])
            if v is not None:fs.append(v);centers.append(t)
        assert len(fs)>=8
        rows.append({"id":q["id"],"singer":q["singer"],"label":q["vowel"],"label_scope":"RECORDING_CONTEXT","input_sha256":h,"seconds":len(y)/16000,"start_sample":st,"voiced_centers":support,"feature_centers":centers,"features":fs})
    pred=cross_singer(rows)
    summary={}
    for route in ("pitch","band","cepstrum","combined"):
        a=[x for x in pred if x["route"]==route];assert len(a)==30
        summary[route]={"correct":sum(x["label"]==x["prediction"] for x in a),"total":len(a),"per_singer":{s:sum(x["label"]==x["prediction"] for x in a if x["singer"]==s) for s in SINGERS},"confusion":[[sum(x["label"]==k and x["prediction"]==v for x in a) for v in LABELS] for k in LABELS]}
    return {"format":"audio-kg-r3-vowel-context-evaluation/1","scope":"DEV_RECORDING_CONTEXT_NOT_PHONEME_TRUTH","manifest_sha256":manifest_sha,"labels":list(LABELS),"recordings":rows,"predictions":pred,"summary":summary}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=pathlib.Path);p.add_argument("manifest_sha");p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    start=time.monotonic();r=run(a.data,a.manifest_sha);r["seconds"]=round(time.monotonic()-start,3);b=canonical(r)
    with a.out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),json.dumps({"seconds":r["seconds"],"audio_seconds":sum(x["seconds"] for x in r["recordings"]),"selected_seconds":30,"feature_windows":sum(len(x["features"]) for x in r["recordings"]),"support_min":min(x["voiced_centers"] for x in r["recordings"]),"support_max":max(x["voiced_centers"] for x in r["recordings"]),"summary":r["summary"]}),flush=True)
