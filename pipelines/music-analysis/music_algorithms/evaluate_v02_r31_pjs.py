"""Fixed PJS pilot: score real human-supplied boundary labels, no training."""
import hashlib,json,pathlib,sys,time
import numpy as np
from scipy.io import wavfile
from .vocal_natural_boundary import evaluate_pcm
from .acquire_v02_r31_pjs import MEMBERS,blob
def sha(b):return hashlib.sha256(b).hexdigest()
def run(root,out):
    start=time.process_time();raw=(root/"manifest.json").read_bytes();m=json.loads(raw)
    if m["downloaded_body_bytes"]>350000000 or len(m["rows"])!=12 or [(x["ordinal"],x["split"],x["label_blob"]) for x in m["rows"]]!=[(x["ordinal"],x["split"],x["blob"]) for x in MEMBERS]:raise ValueError("frozen inventory")
    rows=[]
    for v in m["rows"]:
        i=v["ordinal"];stem=f"pjs{i:03d}";wav=root/(stem+".wav");lab=(root/(stem+".lab")).read_bytes()
        if sha(wav.read_bytes())!=v["audio_sha256"] or sha(lab)!=v["label_sha256"] or blob(lab)!=v["label_blob"]:raise ValueError("member pin")
        rate,x=wavfile.read(wav)
        try:
            if rate!=48000 or x.ndim!=1 or x.dtype.kind!="i":raise ValueError("native mono signed integer PCM")
            y=(x.astype(np.float64)/(2**(x.dtype.itemsize*8-1))).astype("<f4")[:,None]
            q=evaluate_pcm(y,lab,source_rate=rate)
            rows.append(dict(ordinal=i,split=v["split"],state="SCORED",native_frames=len(x),native_rate=rate,result=q))
        except ValueError as e:
            rows.append(dict(ordinal=i,split=v["split"],state="REJECTED",native_frames=len(x),native_rate=rate,reason=str(e)))
    summary={}
    for split in ("dev","heldout_same_corpus","all"):
        selected=[r for r in rows if split=="all" or r["split"]==split]
        valid=[r["result"] for r in selected if r["state"]=="SCORED"]
        stats={}
        for route in ("blind_acoustic_onset","oracle_count_span_equal"):
            stats[route]={}
            for tol in ("25","50","100"):
                rr=[r["routes"][route][tol] for r in valid]
                tp,fp,fn=(sum(r[k] for r in rr) for k in ("tp","fp","fn"))
                n=2*tp+fp+fn
                stats[route][tol]=dict(tp=tp,fp=fp,fn=fn,f1=2*tp/n if n else None,precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn) if tp+fn else None,matched_mae_ms=sum(r["tp"]*(r["matched_mae_ms"] or 0) for r in rr)/tp if tp else None)
        summary[split]=dict(planned=len(selected),scored=len(valid),reference_boundaries=sum(r["reference_boundaries"] for r in valid),reference_outside_detector_support=sum(r["reference_outside_detector_support"] for r in valid),outside_annotation_predictions=sum(r["blind_candidates_outside_annotated_interior"] for r in valid),routes=stats)
    result=dict(format="audio-kg-r31-pjs-natural-boundary/1",scope="SINGLE_CORPUS_DEV_ONLY_MANUAL_REFERENCE_NOT_INDEPENDENTLY_ADJUDICATED",manifest_sha256=sha(raw),rows=rows,summary=summary,cpu_seconds=time.process_time()-start,acceptedClaims=0,production_adoption=False,gpu=False,provider_calls=0,training=False)
    b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    with out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),json.dumps({"summary":summary,"rejected":[{k:v for k,v in r.items() if k!="result"} for r in rows if r["state"]!="SCORED"],"seconds":result["cpu_seconds"]}),flush=True)
if __name__=="__main__":run(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
