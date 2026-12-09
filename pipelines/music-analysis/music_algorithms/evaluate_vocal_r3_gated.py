"""Paired development-only VocalSet comparison, pYIN-derived labels not independent."""
import argparse,bisect,csv,hashlib,io,json,math,pathlib,subprocess,time
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from .vocal_swift_f0 import SwiftPitch
from .vocal_pitch_evaluation import evaluate,check_splits
from .vocal_pitch_fusion import combine
from .vocal_pitch_gated import gated

def sha(b):return hashlib.sha256(b).hexdigest()
def nearest(ts,t):
    i=bisect.bisect_left(ts,t)
    return min([j for j in (i-1,i) if 0<=j<len(ts)],key=lambda j:(abs(ts[j]-t),j))
def run(p,py,pin):
    man=(p/"manifest.json").read_bytes()
    if sha(man)!=pin:raise ValueError("manifest digest")
    items=json.loads(man)["members"];assert len(items)==8
    assert check_splits([(x["singer"],x["split"]) for x in items])==8
    assert all(x["split"]=="dev" for x in items)
    model=SwiftPitch();out=[]
    for item in items:
        q=p/item["id"]
        for role,fn in (("audio","audio.wav"),("raw1","raw1.csv")):
            assert sha((q/fn).read_bytes())==item["members"][role]["sha256"]
        sr,x=wavfile.read(q/"audio.wav")
        assert x.dtype==np.int16 and x.ndim in (1,2)
        y=x.astype(np.float32)/32768
        if y.ndim==2:y=y.mean(axis=1)
        g=math.gcd(sr,16000);y=resample_poly(y,16000//g,sr//g).astype(np.float32)
        scale=max(1.,float(np.max(abs(y))));y/=scale
        np.save(q/"mono16k.npy",y,allow_pickle=False)
        t=time.monotonic();r=model.infer(y);swift_seconds=time.monotonic()-t
        st=[t for t,h in r["rows"]];sv=[h for t,h in r["rows"]]
        code="""import numpy as np,librosa,sys,json,time
x=np.load(sys.argv[1],allow_pickle=False);s=time.monotonic()
f,v,p=librosa.pyin(x,fmin=65,fmax=1200,sr=16000,frame_length=2048,hop_length=512,center=False)
print(json.dumps({"seconds":time.monotonic()-s,"ticks":[1024+512*i for i in range(len(f))],"hz":[float(h) if a and np.isfinite(h) else 0. for h,a in zip(f,v)],"probability":[float(q) if np.isfinite(q) else 0. for q in p]},allow_nan=False))
"""
        a=json.loads(subprocess.check_output([py,"-B","-c",code,str(q/"mono16k.npy")],timeout=40))
        refs=[]
        for row in csv.DictReader(io.StringIO((q/"raw1.csv").read_text(encoding="utf-8-sig")),skipinitialspace=True):
            row={k.strip():v.strip() for k,v in row.items()}
            refs.append((round(float(row["Time (second)"])*16000),float(row["F0"])))
        assert refs and all(b[0]>a[0] for a,b in zip(refs,refs[1:]))
        rt=[t for t,h in refs];ref=[];pred={k:[] for k in ("pyin","swift","swift_fallback","confidence_gate","phase_gate")};seen=set();seen_s=set()
        for t,h,prob in zip(a["ticks"],a["hz"],a["probability"]):
            i=nearest(rt,t);j=nearest(st,t)
            if abs(rt[i]-t)>192 or abs(st[j]-t)>128:continue
            assert i not in seen and j not in seen_s;seen.add(i);seen_s.add(j)
            ref.append((t,refs[i][1]));s=sv[j]
            samples=y[t-1152:t+1152] if t>=1152 and t+1152<=len(y) else None
            args=(s,r["raw_pitch_hz"][j],r["confidence"][j],h,prob)
            for k,v in (("pyin",h),("swift",s),("swift_fallback",combine(s,h,"swift_fallback")),("confidence_gate",gated(*args)),("phase_gate",gated(*args,samples=samples,phase=True))):
                pred[k].append((t,v))
        routes={k:evaluate(ref,v) for k,v in pred.items()}
        # Selective accuracy only among nonabstained known observations, never coverage-free ranking.
        for z in routes.values():
            c=z["counts"];z["selective_overall_accuracy"]=(c["raw_pitch_correct"]+c["correct_unvoiced"])/c["available"] if c["available"] else None
        row={"id":item["id"],"technique":item["technique"],"singer":item["singer"],"audio_seconds":len(y)/16000,"common":len(ref),"reference_rows":len(refs),"pyin_seconds":a["seconds"],"swift_seconds":swift_seconds,"routes":routes}
        out.append(row);print("CASE",json.dumps(row,allow_nan=False),flush=True)
    return {"format":"audio-kg-r3-gated-dev/1","manifest_sha256":pin,"rows":out,"scope":"DEV_ALGORITHM_DERIVED_PYIN_REFERENCE","independent_accuracy":"NOT_ASSESSED","policy_fitted":False}
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("reference",type=pathlib.Path);a.add_argument("pyin_python");a.add_argument("manifest_sha256");a.add_argument("output",type=pathlib.Path);x=a.parse_args()
    r=run(x.reference,x.pyin_python,x.manifest_sha256)
    b=json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    with x.output.open("xb") as f:f.write(b)
    print("RESULT",sha(b),json.dumps({"clips":len(r["rows"]),"seconds":sum(x["audio_seconds"] for x in r["rows"]),"common":sum(x["common"] for x in r["rows"]),"routes":{k:{n:sum(x["routes"][k]["counts"][n] for x in r["rows"]) for n in r["rows"][0]["routes"][k]["counts"]} for k in r["rows"][0]["routes"]},"pyin_seconds":sum(x["pyin_seconds"] for x in r["rows"]),"swift_seconds":sum(x["swift_seconds"] for x in r["rows"])}),flush=True)
