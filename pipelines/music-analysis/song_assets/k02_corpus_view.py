"""K02 rebuildable, sealed-SAP corpus candidate view; no independent fact store."""
import json
from pathlib import Path
from collections import defaultdict
import sap

def member_root(root, anchor):
    """Explicit member-specific root resolver; legacy common root unchanged."""
    return Path(root(anchor) if callable(root) else root)

def _member(root, anchor, authorize):
    source,build,seal=(anchor[k] for k in ("source_sha256","build_id","seal_sha256"))
    sap.need(set(anchor)=={"source_sha256","build_id","seal_sha256"} and all(sap.pin(x) for x in (source,build,seal)),"K02 member pins")
    sap.need(authorize(source,build,seal) is True,"K02 current member authority")
    p=member_root(root,anchor)/source/build
    sap.need(p.is_dir() and not p.is_symlink() and not p.parent.is_symlink(),"K02 member path")
    sap.need(sap.verify(p,expected_seal=seal)==build and sap.read_json(p/"seal.json")["format"]=="audio-kg-sap-seal/2","K02 seal identity")
    db=sap.ro(p/"manifest.sqlite")
    try:
        row=db.execute("SELECT content_sha256,build_id,status,sample_rate_hz,frame_count,source_channels,accepted_claims FROM package").fetchone()
        sap.need(row[:3]==(source,build,"PARTIAL") and row[-1]==0,"K02 source scope")
        a=db.execute("SELECT path,sha256 FROM artifact WHERE id='song-knowledge'").fetchone()
        sap.need(a is not None,"K02 knowledge missing")
        z=sap.read_json(sap.safe(p,a[0])); clock=dict(zip(("sample_rate_hz","frame_count","source_channels"),row[3:6]))
        sap.need(z["source_sha256"]==source and z["clock"]==clock and z["acceptedClaims"]==0 and z["knowledge_admission"]=="NONE","K02 knowledge binding")
        indexed={i:(json.loads(l),json.loads(s),state) for i,l,s,state in db.execute("SELECT id,locator_json,summary_json,state FROM part WHERE artifact_id='song-knowledge' AND kind='song_knowledge'")}
        records=z["records"];sap.need(len(records)==len(indexed) and len(indexed)==len({x["id"] for x in records}),"K02 full knowledge index")
        out=[]
        for j,x in enumerate(records):
            i=x["id"]; loc,summary,state=indexed[i]
            sap.need(loc=={"kind":"json_pointer","pointer":"/records/"+str(j)} and summary["native_interval"]==x["interval"] and summary["knowledge_state"]==x["state"] and state=={"MISSING":"AMBIGUOUS","CANDIDATE":"CANDIDATE","MEASURED_SCOPE":"MEASURED"}[x["state"]] and x["acceptedClaims"]==0,"K02 indexed record identity")
            if x["interval"] is not None:
                lo,hi=x["interval"];sap.need(type(lo) is int and type(hi) is int and 0<=lo<hi<=clock["frame_count"],"K02 native interval")
            ref=dict(source_sha256=source,build_id=build,seal_sha256=seal,part_id=i,artifact_sha256=a[1],json_pointer=loc["pointer"],native_interval=x["interval"],state=x["state"])
            out.append((x,ref))
        return dict(anchor=anchor,clock=clock,knowledge_records=len(records)),out
    finally:db.close()

def build_view(root, members, *, authorize):
    """Explicit one chosen build/source, no automatic latest or title grouping."""
    sap.need(isinstance(members,list) and 1<=len(members)<=50 and callable(authorize),"K02 bounded membership")
    sap.need(len({m["source_sha256"] for m in members})==len(members),"K02 duplicate source")
    mm=[]; groups=defaultdict(list); observed=defaultdict(set)
    for m in sorted(members,key=lambda x:x["source_sha256"]):
        member,records=_member(root,m,authorize);mm.append(member)
        for x,ref in records:
            if x["state"]=="MISSING":continue
            kind=x["kind"]; observed[kind].add(m["source_sha256"])
            # Exact candidate label transitions, not harmonic function or style.
            if kind=="musical_label_transition" and x["state"]=="CANDIDATE":
                v=x["value"]; typ=v["kind"]; val=v["value"]
                if typ=="CHORD_LABEL_TRANSITION":
                    key=(typ,v["track"],val["vocabulary"],val["from_label"],val["to_label"])
                elif typ=="NOTE_LABEL_TRANSITION":
                    key=(typ,v["track"],val["delta_semitones"])
                else:raise ValueError("K02 transition kind")
                groups[key].append(ref)
    sources={m["anchor"]["source_sha256"] for m in mm}; patterns=[]
    for key,refs in sorted(groups.items(),key=lambda x:sap.canonical(list(x[0]))):
        support={x["source_sha256"] for x in refs}
        patterns.append(dict(key=list(key),state="CANDIDATE",supporting_sources=sorted(support),other_observed_sources=sorted(observed["musical_label_transition"]-support),unassessed_sources=sorted(sources-observed["musical_label_transition"]),denominator=len(sources),evidence=sorted(refs,key=lambda x:(x["source_sha256"],x["part_id"])),limits="Observed candidate labels only; other observations are not verified counterexamples."))
    result=dict(format="audio-kg-k02-corpus-view/1",members=mm,source_count=len(mm),patterns=patterns,observed_kind_sources={k:sorted(v) for k,v in sorted(observed.items())},independent_accuracy="NOT_ASSESSED",acceptedClaims=0)
    return dict(result,view_sha256=sap.digest(sap.canonical(result)))

def readback(root, view, *, authorize):
    actual=build_view(root,[m["anchor"] for m in view["members"]],authorize=authorize)
    sap.need(actual==view,"K02 view drift")
    return actual
