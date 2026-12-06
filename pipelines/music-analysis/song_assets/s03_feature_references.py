"""Bounded S03 rhythm and typed feature references; no inferred musical truth."""
import json
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_normalization_quality as q
from pipeline_v2_normalize import sha

RHYTHM_RECIPE=dict(format="s03-beat-span/1",stride=4,intervals=4,max_gap_ratio=1.25,scope="FOUR_CANDIDATE_BEAT_GAPS_NOT_METER_OR_LOOP")
FEATURE_KEYS={"acoustic":{"start_frame","end_frame","rms_linear","peak_linear","samples_above_full_scale"},
 "pitch":{"frame","hz","valid","rms","native_interval","voiced_coverage"},
 "timbre":{"native_interval","valid","descriptor","native_support"}}
def beat_spans(events,clock):
    """Four non-overlapping candidate beat gaps, fifth point is exclusive end.
    Only internally regular groups; no downbeat, meter or seamless loop claim."""
    R=clock["sample_rate_hz"];points=sorted((x for x in events if x["kind"]=="beat" and x["track"]=="mix" and x["state"]=="CANDIDATE"),key=lambda x:(x["start_frame"],x["id"]))
    out=[];rejected=0
    for i in range(0,len(points)-4,4):
        group=points[i:i+5];p=[x["start_frame"] for x in group];g=[b-a for a,b in zip(p,p[1:])]
        if min(g)<R/5 or max(g)>2*R or max(g)>1.25*min(g):
            rejected+=1;continue
        c.bounds(p[0],p[-1],clock)
        out.append(dict(start_frame=p[0],end_frame=p[-1],record_ids=[x["id"] for x in group],gaps=g))
    return out,rejected

def feature_windows(root,report,intervals):
    """Resolve typed original feature windows; overlap is not inferred sample support."""
    clock=report["clock"];out={};windows={}
    db=sap.ro(root/"manifest.sqlite")
    try:
        for oid,quality in sorted(report["numeric_quality"].items()):
            role=report["observations"][oid]["role"]
            c.need(role in FEATURE_KEYS and role not in windows,"S03 numeric role uniqueness")
            path,h=db.execute("SELECT path,sha256 FROM artifact WHERE id=?",(role,)).fetchone()
            raw=sap.safe(root,path).read_bytes()
            obs=report["observations"][oid]
            c.need(h==obs["payload_sha256"]==sha(raw) and q.numeric(role,raw,quality["scope"],clock)==quality,"S03 typed evidence")
            arr=q.arrays(raw,FEATURE_KEYS[role])
            span=np.column_stack((arr["start_frame"],arr["end_frame"])) if role=="acoustic" else arr["native_interval"]
            windows[role]=(oid,h,arr,span)
    finally:db.close()
    c.need(len(intervals)*sum(len(v[3]) for v in windows.values())<=1000000,"S03 feature pair bound")
    for x in intervals:
        a,b=x["start_frame"],x["end_frame"];refs=[]
        for role,(oid,h,arr,span) in sorted(windows.items()):
            for i,(u,v) in enumerate(span.tolist()):
                lo,hi=max(a,u),min(b,v)
                if lo>=hi:continue
                valid=role=="acoustic" or bool(arr["valid"][i])
                support=arr["native_support"][i].tolist() if role=="timbre" and valid else None
                # Digest original typed row, including dtype and shape, not a new interpolated feature.
                row={k:dict(dtype=str(v.dtype),shape=list(np.asarray(v[i]).shape),sha256=sha(np.asarray(v[i]).tobytes())) for k,v in sorted(arr.items())}
                refs.append(dict(role=role,observation_id=oid,artifact_id=role,artifact_sha256=h,row_index=i,
                    native_window=[u,v],intersection=[lo,hi],state="MEASURED_WINDOW" if role=="acoustic" else "CANDIDATE_VALID" if valid else "ABSTAINED",
                    native_support=support,row_sha256=sha(c.canonical(row)),scope="WINDOW_GEOMETRY_NOT_SUBWINDOW_FEATURE"))
        c.need(len(refs)<=30000,"S03 feature reference bound")
        out[x["id"]]=refs
    c.need(sum(map(len,out.values()))<=30000,"S03 aggregate feature reference bound")
    return out

def structure_candidates(sections):
    """Only explicit upstream repeat_group; never infer a repeat from duration."""
    out=[]
    c.need(len(sections)<=256,"S03 section pair bound")
    for i,a in enumerate(sections):
        for b in sections[i+1:]:
            group=a["value"]["repeat_group"]
            if group is not None and group==b["value"]["repeat_group"] and a["end_frame"]<=b["start_frame"]:
                out.append(dict(predicate="candidate_repeats",from_record=a["id"],to_record=b["id"],repeat_group=group,
                    state="CANDIDATE",scope="UPSTREAM_REPEAT_GROUP_NOT_INDEPENDENT_TRUTH"))
    return out
