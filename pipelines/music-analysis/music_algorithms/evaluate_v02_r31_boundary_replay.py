"""Replay retained constructed feature-cell sequences, not natural boundaries."""
import argparse,hashlib,json,pathlib,time
from .vocal_boundary_reference import boundary_score
PIN="655fa6c56a128fd9e254b030ca937f5195bb73c6b0d56c786d2a4310d1395509"
def run(source):
    raw=source.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError("exact prior receipt")
    q=json.loads(raw)
    if q["scope"]!="CONSTRUCTED_FEATURE_CELL_SEQUENCE_DEV_ONLY" or len(q["cases"])!=24:raise ValueError("scope")
    rows=[]
    for c in q["cases"]:
        seq=c["sequence"];dur=c["reference_durations"];n=sum(dur)
        ref=[sum(dur[:i]) for i in range(1,len(dur))]
        z=c["alignment"];pred={"framewise":[i for i in range(1,n) if z["free_cells"][i]!=z["free_cells"][i-1]],"equal":[i*n//len(seq) for i in range(1,len(seq))],"hsmm":[i for i in range(1,n) if z["cells"][i]!=z["cells"][i-1]]}
        if len(z["cells"])!=n or len(z["free_cells"])!=n:raise ValueError("cell inventory")
        rows.append(dict(singer=c["singer"],case=c["case"],reference=ref,scores={k:{str(t):boundary_score(ref,v,t) for t in (1,2)} for k,v in pred.items()}))
    summary={}
    for k in ("framewise","equal","hsmm"):
        summary[k]={}
        for t in ("1","2"):
            a=[r["scores"][k][t] for r in rows];tp,fp,fn=(sum(x[k] for x in a) for k in ("tp","fp","fn"))
            errors=[abs(i-j) for x in a for i,j in x["pairs"]]
            summary[k][t]=dict(tp=tp,fp=fp,fn=fn,reference=tp+fn,predicted=tp+fp,f1=2*tp/(2*tp+fp+fn),matched_mae_cells=sum(errors)/len(errors) if errors else None)
    return dict(format="audio-kg-r31-boundary-replay/1",scope=q["scope"],source_sha256=PIN,cases=rows,summary=summary,natural_audio_runs=0,acceptedClaims=0,production_adoption=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();t=time.process_time();z=run(a.source);z["cpu_seconds"]=time.process_time()-t
    b=json.dumps(z,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    with a.out.open("xb") as f:f.write(b)
    print("RESULT",hashlib.sha256(b).hexdigest(),len(b),json.dumps({k:v for k,v in z.items() if k!="cases"}),flush=True)
