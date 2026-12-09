"""Actual retained structure plan and targeted bounded source rerun."""
import argparse,pathlib
from evaluate_v02_r31_new_source_pilot import *
from v02_r31_structure_selection import select
STRUCTURE="c68ad521251328a6d52b8c68eb430fa663a0f7efb1babaa4e44ba09601fdd0fa"
def plan(w):
    _,inputs=scan(w)
    root=w/"v02-r1-e08-k02-structure-supplement-317-ecc708ec-r2"
    manifest=exact(root/"result.private.json",STRUCTURE);pins={x["ordinal"]:x["receipt_sha256"] for x in manifest["rows"]}
    need(set(pins)==set(inputs),"structure membership")
    rows={}
    for i,(_,base,z,_) in inputs.items():
        q=exact(root/f"{i:02}.json",pins[i]);need(q["anchor"]["source_sha256"]==z["source_sha256"],"structure source")
        clock=z["clock"];timeline=parse(base["02_TIMELINE_COMPACT.json"],4194304)
        x=select(window_candidates(timeline,clock),clock,q)
        x["structure_sha256"]=pins[i];x["source_sha256"]=z["source_sha256"]
        rows[i]=x
    return rows
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
    rows=plan(a.work);b=canonical({"format":"audio-kg-r31-structure-selection/1","rows":[{"ordinal":i,**x} for i,x in rows.items()]})
    with a.out.open("xb") as f:f.write(b)
    print("PLAN",sha(b),len(b),json.dumps([{"i":i,"reason":x["reason"],"baseline":[v["native_frames"] for v in x["baseline"]],"selected":[v["native_frames"] for v in x["selected"]],"ratio":[v["activity_ratio"] for v in x["selected"]]} for i,x in rows.items()]),flush=True)
    # Target only observed problematic low-activity candidates, where plan actually changes.
    targets=tuple(i for i in (4,13,15,18) if [x["native_frames"] for x in rows[i]["selected"]]!=[x["native_frames"] for x in rows[i]["baseline"]])
    print("TARGETS",targets,flush=True)
    if targets:run(a.work,a.out.with_suffix(".actual"),targets,rows)
