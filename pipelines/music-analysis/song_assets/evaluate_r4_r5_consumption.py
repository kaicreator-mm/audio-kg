"""Actual historical evidence consumption; no render/inference or source writes."""
import hashlib,json,pathlib,sys
import numpy as np
from scipy.io import wavfile
from r4_r5_consumption import PINS,SCOPE,catalog,decide
MANIFEST="c9ce3ea81d82bef0f7cc81154b4f10d3c37877a0d39239f649a815478eee344f"
def sha(b):return hashlib.sha256(b).hexdigest()
def pcm(p,fh,ph,frames):
    b=p.read_bytes()
    if sha(b)!=fh:raise ValueError("WAV pin")
    rate,x=wavfile.read(p)
    if x.dtype.kind=="i":x=(x.astype(np.float64)/2**(x.dtype.itemsize*8-1)).astype("<f4")
    if rate!=48000 or x.dtype!=np.dtype("<f4") or x.ndim!=1 or len(x)!=frames or not np.isfinite(x).all() or np.max(abs(x))>1 or sha(x.tobytes())!=ph:raise ValueError("PCM pin")
    return len(b)
def main(d,root):
    raw={p:(d/p).read_bytes() for p in PINS};entries=catalog(raw)
    source=root/"pjs-pilot-7575165087";m=(source/"manifest.json").read_bytes()
    if sha(m)!=MANIFEST:raise ValueError("manifest")
    records={r["ordinal"]:r for r in json.loads(m)["rows"]}
    if json.loads(m)["usage"]!="PRIVATE_RD_ONLY_NO_TRAINING_NO_DISTRIBUTION_NO_GEMINI":raise ValueError("scope")
    positives={};sources=set();degraded=set();out=[]
    for name,folder,route in (("COMPOSITION-DEV-ACTUAL-RESULT.json","r4-composition-98b30117","repair_production"),("EXPANDED-TIMING-BASELINE-DEV-ACTUAL-RESULT.json","r4-expanded-timing-d5c01600","timing")):
        doc=json.loads(raw[name]);private=(root/folder/"result.json").read_bytes()
        if sha(private)!=doc["raw_private_result_sha256"] or json.loads(private)!=doc["actual"]:raise ValueError("private receipt")
        for r in doc["actual"]["rows"]:
            i=r["ordinal"];rec=records[i]
            if rec["split"]!="dev" or rec["audio_sha256"]!=r["source_sha256"]:raise ValueError("source")
            pcm(source/f"pjs{i:03d}.wav",r["source_sha256"],r["reference_pcm_sha256"],r["frames"]);sources.add(i)
            if route=="repair_production":
                q=r["damaged"];pcm(root/folder/f"{i:03d}-damaged.wav",q["sha256"],q["pcm_sha256"],r["frames"]);degraded.add(i)
                q=r["final"];e=entries[(route,r["source_sha256"])]
                n=pcm(root/folder/f"{i:03d}-final.wav",q["sha256"],q["pcm_sha256"],r["frames"])
                positives[(route,r["source_sha256"])]=dict(e,bytes=n)
            else:
                for k in ("wsola","atempo"):
                    q=r["routes"][k];e=entries[("timing_"+k,r["source_sha256"])]
                    n=pcm(root/folder/f"{i:03d}-{k}.wav",q["wav_sha256"],q["receipt"]["output_sha256"],r["frames"])
                    positives[("timing_"+k,r["source_sha256"])]=dict(e,bytes=n)
    doc=json.loads(raw["TEMPORAL-COMPOSITION-DEV-ACTUAL-RESULT.json"]);p=(root/"r4-temporal-54a3f8d8/result.json").read_bytes()
    if sha(p)!=doc["raw_private_result_sha256"] or json.loads(p)!=doc["actual"]:raise ValueError("negative receipt")
    allowed={r["audio_sha256"] for r in records.values() if r["split"]=="dev" and r["ordinal"] in sources}
    def auth(s,scope,receipt):return s in allowed and scope==SCOPE and receipt==MANIFEST
    def verify(e):
        v=positives.get((e["route"],e["source_sha256"]))
        return v is not None and {k:x for k,x in v.items() if k!="bytes"}==e
    for e in entries.values():
        req=dict(consumer=e["consumers"][0],route=e["route"],source_sha256=e["source_sha256"],input_pcm_sha256=e["input_pcm_sha256"],candidate_pcm_sha256=e["candidate_pcm_sha256"],scope=SCOPE,rights_receipt_sha256=MANIFEST)
        q=decide(raw,req,authorize=auth,verify_artifact=verify)
        expected="EVALUATION_ONLY" if e["state"]=="CANDIDATE" else e["state"]
        if q["state"]!=expected or q["execution_authority"] or q["publication"]:raise ValueError("policy")
        out.append(q)
    result=dict(format="audio-kg-r4-r5-historical-consumption-actual/1",source_readback=len(sources),degraded_readback=len(degraded),candidate_readback=len(positives),private_receipts=3,decisions=out,source_audio_rendered=0,production_adoption=False,acceptedClaims=0)
    b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    print("RESULT",sha(b),len(b),b.decode(),flush=True)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
