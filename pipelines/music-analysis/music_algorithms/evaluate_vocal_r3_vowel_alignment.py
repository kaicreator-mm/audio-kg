"""Known splice indices of real measured feature cells, not natural phoneme transitions."""
import argparse,hashlib,json,pathlib,collections,time
import numpy as np
from .vocal_vowel_context import fit,LABELS
from .vocal_vowel_alignment import infer,evaluate_cells
PIN="9bc3af91684322f14ef127931fe2032b7d68873e0bd5c80a8d6e2c8b685fbaf1"
PLANS=[("aeiou",(4,10,5,9,6)),("uoiea",(9,4,8,5,10)),("aioau",(6,9,4,10,5)),("euoie",(10,5,9,4,8))]
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def run(source):
    b=source.read_bytes()
    if sha(b)!=PIN:raise ValueError("exact prior evidence required")
    j=json.loads(b);rows=j["recordings"]
    singers=sorted(set(r["singer"] for r in rows))
    assert len(rows)==30 and len(singers)==6
    out=[]
    for s in singers:
        tr=[r for r in rows if r["singer"]!=s];te={r["label"]:r for r in rows if r["singer"]==s}
        assert set(te)==set(LABELS) and len(tr)==25
        m=fit(tr,"band")
        for k,(seq,durations) in enumerate(PLANS):
            x=[];truth=[];support=[]
            for i,(label,n) in enumerate(zip(seq,durations)):
                r=te[label];start=(k+2*i)% (len(r["features"])-n+1)
                assert len(r["features"])==14
                sub=r["features"][start:start+n]
                x.extend(v["band"] for v in sub);truth.extend([label]*n)
                support.append({"recording":r["id"],"source_sha256":r["input_sha256"],"centers":r["feature_centers"][start:start+n]})
            bounds=[(2,14)]*len(seq);z=infer(x,m,seq,bounds)
            assert z["state"]=="CONDITIONAL_CANDIDATE"
            # Deterministic wrong order, same label multiset, distinct neighbors.
            wrong=seq[1:]+seq[:1]
            if any(a==b for a,b in zip(wrong,wrong[1:])):wrong=seq[::-1]
            assert wrong!=seq and sorted(wrong)==sorted(seq)
            q=infer(x,m,wrong,bounds)
            assert q["state"]=="CONDITIONAL_CANDIDATE"
            # Equal-duration sequence, no hidden reference durations.
            edges=[i*len(x)//len(seq) for i in range(len(seq)+1)]
            equal=[v for i,v in enumerate(seq) for _ in range(edges[i+1]-edges[i])]
            stats={r:evaluate_cells(truth,seq,p) for r,p in (("framewise",z["free_cells"]),("equal",equal),("hsmm",z["cells"]))}
            out.append({"singer":s,"case":k,"sequence":seq,"reference_durations":durations,"support":support,"stats":stats,"alignment":z,"wrong_sequence":wrong,"wrong_alignment":q,
                        "correct_lower_cost":z["cost"]<q["cost"],"cost_tie":abs(z["cost"]-q["cost"])<1e-9})
    summary={}
    for r in ("framewise","equal","hsmm"):
        q=[x["stats"][r] for x in out];err=[v for x in q if x["boundary_errors_cells"] is not None for v in x["boundary_errors_cells"]]
        summary[r]={"correct_cells":sum(x["correct_cells"] for x in q),"cells":sum(x["cells"] for x in q),"ordinal_sequences":sum(x["ordinal_boundaries_available"] for x in q),"boundaries_scored":len(err),"boundaries_reference":sum(x["reference_boundaries"] for x in q),"mae_cells":float(np.mean(err)) if err else None,"within_one":sum(v<=1 for v in err),"within_two":sum(v<=2 for v in err)}
    summary["wrong_order"]={"correct_lower_cost":sum(x["correct_lower_cost"] for x in out),"ties":sum(x["cost_tie"] for x in out),"cases":len(out),"correct_excess_median":float(np.median([x["alignment"]["excess_cost_per_cell"] for x in out])),"wrong_excess_median":float(np.median([x["wrong_alignment"]["excess_cost_per_cell"] for x in out]))}
    return {"format":"audio-kg-r3-vowel-alignment/1","scope":"CONSTRUCTED_FEATURE_CELL_SEQUENCE_DEV_ONLY","input_sha256":PIN,"cell_grid_ms":64,"cases":out,"summary":summary}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    start=time.monotonic();r=run(a.source);r["seconds"]=round(time.monotonic()-start,3);b=canonical(r)
    with a.out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),json.dumps({"seconds":r["seconds"],"cases":len(r["cases"]),"summary":r["summary"],"singer_details":[{"singer":s,"hsmm_correct":sum(x["stats"]["hsmm"]["correct_cells"] for x in r["cases"] if x["singer"]==s),"framewise_correct":sum(x["stats"]["framewise"]["correct_cells"] for x in r["cases"] if x["singer"]==s),"wrong_order_lower":sum(not x["correct_lower_cost"] for x in r["cases"] if x["singer"]==s)} for s in sorted(set(x["singer"] for x in r["cases"]))]}))
