"""Run only against pinned retained source-host artifacts; no upload or provider calls."""
import argparse,hashlib,json,math,pathlib
import numpy as np
from scipy.signal import resample_poly
from scipy.io import wavfile
from .vocal_professional_evidence import build,canonical,digest
from .vocal_swift_f0 import SwiftPitch
PARENT_SHA="dc29726e01ed068f1c1c41c61e8500e9103f9635e528606374b0e682ef5b0570"
PINS={"reference-pilot-v11":"2074a4133ac7e3909bbb736fcacaedbb35a4900e88605431b832f6e0e3ec53ad","reference-diverse-7547331057":"becb90a5401329beda296d9083fedbc0f295d4f441b6edd97e2d3a10644dd60b"}

def verify(path,pin):
    b=path.read_bytes()
    if digest(b)!=pin:raise ValueError(f"digest mismatch: {path.name}")
    return b
def normalized(y,sr):
    g=math.gcd(sr,16000)
    z=resample_poly(y,16000//g,sr//g).astype("<f4")
    scale=max(1.,float(np.max(abs(z))))
    return (z/scale).astype("<f4"),scale
def run(work,model_dir):
    old=work/"v02-r2-vocal-pair-341-7543466270"
    parent=json.loads(verify(old/"result.json",PARENT_SHA))
    m=SwiftPitch();out=[]
    for x in parent["rows"]:
        c=x["clip"];cid=c["id"]
        for role in ("vocals","residual"):
            pin=x["separation"][role+"_sha256"]
            raw=verify(old/(cid+"-"+role+".f32"),pin)
            if len(raw)!=352800*2*4:raise ValueError("unexpected retained role geometry")
            y,scale=normalized(np.frombuffer(raw,dtype="<f4").reshape(352800,2).mean(axis=1),44100)
            b={"clip_id":cid,"role":"estimated_"+role,"source_sha256":c["source_sha256"],"role_sha256":pin,"pcm_sha256":digest(y.tobytes()),"role_rate":44100,"role_channels":2,"scale_divisor":scale,"source_record_sha256":PARENT_SHA}
            # Do not infer native rate from separated PCM rate or clip duration.
            # Keep declared original sample extent without mapping unless explicit source rate is available.
            b["declared_native_frames"]=c["native_frames"]
            rate=c.get("native_sample_rate")
            if type(rate)==int and len(c["native_frames"])==2:
                b["native_support"]={"start":c["native_frames"][0],"end_exclusive":c["native_frames"][1],"rate":rate}
            out.append(build(y,b,m))
    for name,pin in PINS.items():
        p=model_dir/name
        for q in json.loads(verify(p/"manifest.json",pin))["members"]:
            ap=p/q["id"]/"audio.wav";h=q["members"]["audio"]["sha256"]
            verify(ap,h);sr,x=wavfile.read(ap)
            if x.dtype!=np.int16:raise ValueError("unexpected WAV format")
            y=x.astype(np.float32)/32768
            if y.ndim==2:y=y.mean(axis=1)
            z,scale=normalized(y,sr)
            b={"clip_id":q["id"],"role":"solo_dev","source_sha256":h,"role_sha256":h,"pcm_sha256":digest(z.tobytes()),"source_record_sha256":pin,"native_support":{"start":0,"end_exclusive":len(x),"rate":sr},"scale_divisor":scale}
            out.append(build(z,b,m))
    if len(out)!=20:raise ValueError("unexpected input count")
    return {"format":"audio-kg-professional-vocal-evidence-batch/1","scope":"DEV_ENGINEERING_ONLY","items":out}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("model_dir",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);a=p.parse_args()
    x=run(a.work,a.model_dir);b=canonical(x)
    with a.output.open("xb") as f:f.write(b)
    print(json.dumps({"sha256":digest(b),"items":len(x["items"]),"regions":sum(len(q["regions"]) for q in x["items"]),"boundaries":sum(len(q["boundaries"]) for q in x["items"]),"native_bound":sum(q["clock"]["state"]=="NATIVE_SUPPORT_BOUND" for q in x["items"])}))
