"""Educational held-out stem control; no production training or source claims."""
import argparse,json,hashlib,pathlib,subprocess,collections,time
import numpy as np
from scipy.signal import resample_poly
from .vocal_vowel_context import fit,SIZE
from .vocal_vowel_open_set import band,calibrate,classify
PIN="9bc3af91684322f14ef127931fe2032b7d68873e0bd5c80a8d6e2c8b685fbaf1"
STEM="5e0f133467dd04a2de18f994aec8f0bca419de6e7ba6f963bf37c46198444cb8"
MANIFEST="233bb2d5acc5472480dae631753500e79b7e9024b3312892c3d9f59b9b60c3d9"
ROUTES=("forced","distance_only","selective")
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def controls(root):
    b=(root/"reference-manifest.json").read_bytes();assert sha(b)==MANIFEST
    p=root/"reference-01.stem.mp4";assert sha(p.read_bytes())==STEM
    groups={};t=np.arange(SIZE)/16000;rng=np.random.default_rng(37614)
    for name,xs in (("silence",[np.zeros(SIZE)]*10),("noise",[rng.normal(size=SIZE) for _ in range(10)]),("periodic",[np.sin(2*np.pi*f*t) for f in range(100,1100,100)])):
        groups[name]={"total":len(xs),"excluded_low_energy":0,"features":[band(x) for x in xs]}
    for i,name in enumerate(("drums","bass","other","vocals"),1):
        z=subprocess.run(["ffmpeg","-v","error","-nostdin","-xerror","-i",str(p),"-map",f"0:a:{i}","-c:a","pcm_f32le","-f","f32le","-"],capture_output=True,check=True,timeout=20)
        assert not z.stderr and len(z.stdout)==300032*8
        y=resample_poly(np.frombuffer(z.stdout,dtype="<f4").reshape(-1,2).mean(axis=1),160,441)
        xs=np.lib.stride_tricks.sliding_window_view(y,SIZE)[::1024]
        e=np.mean(xs.astype(float)**2,axis=1)
        keep=e>=e.max()*1e-3
        groups[name]={"total":len(xs),"excluded_low_energy":int((~keep).sum()),"features":[band(x) for x in xs[keep]]}
    return groups
def run(source,root):
    b=source.read_bytes();assert sha(b)==PIN
    rows=json.loads(b)["recordings"];assert len(rows)==30
    gs=controls(root);out=[]
    for s in sorted({x["singer"] for x in rows}):
        tr=[x for x in rows if x["singer"]!=s];te=[x for x in rows if x["singer"]==s];assert len(tr)==25 and len(te)==5
        th=calibrate(tr);m=fit(tr,"band");known=[]
        for r in te:
            for i,f in enumerate(r["features"]):
                known.append({"id":r["id"],"center":r["feature_centers"][i],"label":r["label"],**classify(f["band"],m,th)})
        neg={k:[classify(x,m,th) for x in g["features"]] for k,g in gs.items()}
        out.append({"singer":s,"threshold":th,"known":known,"controls":neg})
    summary={}
    for route in ROUTES:
        k=[q for f in out for q in f["known"]]
        summary[route]={"known_total":len(k),"known_accepted":sum(q[route] is not None for q in k),"known_correct":sum(q[route]==q["label"] for q in k),"controls":{name:{"accepted":sum(q[route] is not None for f in out for q in f["controls"][name]),"decisions":sum(len(f["controls"][name]) for f in out),"per_fold":[sum(q[route] is not None for q in f["controls"][name]) for f in out]} for name in gs}}
    return {"format":"audio-kg-r3-vowel-open-set/1","scope":"DEV_VOWEL_CONTEXT_AND_EDUCATIONAL_STEM_CONTROL_ONLY","input_sha256":PIN,"stem_sha256":STEM,"stem_manifest_sha256":MANIFEST,"groups":{k:{a:v for a,v in g.items() if a!="features"}|{"eligible":len(g["features"])} for k,g in gs.items()},"folds":out,"summary":summary}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=pathlib.Path);p.add_argument("root",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    t=time.monotonic();r=run(a.source,a.root);r["seconds"]=round(time.monotonic()-t,3);b=canonical(r)
    with a.out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),json.dumps({"seconds":r["seconds"],"groups":r["groups"],"summary":r["summary"],"calibration":[{"singer":f["singer"],**f["threshold"]} for f in r["folds"]]}),flush=True)
