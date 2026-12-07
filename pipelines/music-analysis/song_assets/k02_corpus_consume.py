"""K02 sealed member consumption, exact evidence, typed patterns and playback.
Derived query results only. No independent song fact database or usage grant.
"""
import base64,json,re
from pathlib import Path
from collections import defaultdict
import sap
import k02_corpus_view as base

def pointer(obj,path):
    sap.need(isinstance(path,str) and path.startswith("/"),"K02 pointer")
    for part in path[1:].split("/"):
        sap.need(re.search(r"~(?![01])",part) is None,"K02 pointer escape")
        k=part.replace("~1","/").replace("~0","~")
        if isinstance(obj,dict):
            sap.need(k in obj,"K02 pointer key");obj=obj[k]
        elif isinstance(obj,list):
            sap.need(re.fullmatch(r"0|[1-9][0-9]*",k) is not None and int(k)<len(obj),"K02 pointer index");obj=obj[int(k)]
        else:raise ValueError("K02 pointer scalar")
    return obj

def typed_key(x):
    v=x["value"];kind=v["kind"];val=v["value"]
    if kind=="CHORD_LABEL_TRANSITION":return (kind,v["track"],val["vocabulary"],val["from_label"],val["to_label"])
    if kind=="NOTE_LABEL_TRANSITION":return (kind,v["track"],val["delta_semitones"])
    raise ValueError("K02 transition kind")

def scope(key):return key[:3] if key[0]=="CHORD_LABEL_TRANSITION" else key[:2]

class Member:
    def __init__(self,root,anchor,*,authorize):
        self.anchor=anchor;self.root=base.member_root(root,anchor);self.auth=authorize
        self.member,rows=base._member(self.root,anchor,authorize);self.records={r["id"]:(r,ref) for r,ref in rows}
        self.path=self.root/anchor["source_sha256"]/anchor["build_id"]
        db=sap.ro(self.path/"manifest.sqlite")
        try:
            self.assets={a:(p,h) for a,p,h in db.execute("SELECT id,path,sha256 FROM artifact")}
            self.parts={i:(a,json.loads(l),lo,hi) for i,a,l,lo,hi in db.execute("SELECT id,artifact_id,locator_json,start_frame,end_frame FROM part")}
        finally:db.close()
        self.cache={}
    def current(self):
        a=self.anchor;sap.need(self.auth(a["source_sha256"],a["build_id"],a["seal_sha256"]) is True,"K02 current evidence authority")
    def bytes(self,aid):
        self.current()
        p,h=self.assets[aid]
        if aid not in self.cache:
            raw=sap.safe(self.path,p).read_bytes();sap.need(sap.digest(raw)==h,"K02 evidence asset pin")
            self.cache[aid]=raw
        return self.cache[aid]
    def evidence(self,ref):
        self.current();aid=ref["artifact_id"];sap.need(aid in self.assets and ref["artifact_sha256"]==self.assets[aid][1],"K02 evidence artifact identity")
        path,h=self.assets[aid];raw=self.bytes(aid);part=ref.get("part_id");ptr=ref.get("json_pointer");val=None
        if part is not None:
            sap.need(part in self.parts,"K02 evidence part missing")
            a,loc,lo,hi=self.parts[part];sap.need(a==aid and ptr is None,"K02 evidence part identity")
            if loc["kind"]=="record":
                hits=[x for x in (json.loads(l) for l in raw.splitlines()) if x["id"]==loc["id"]]
                sap.need(len(hits)==1 and (hits[0]["start_frame"],hits[0]["end_frame"])==(lo,hi),"K02 event coordinates");val=hits[0]
            elif loc["kind"]=="json_pointer":val=pointer(json.loads(raw),loc["pointer"])
            else:raise ValueError("K02 unsupported evidence locator")
        elif ptr is not None:val=pointer(json.loads(raw),ptr)
        if "object_sha256" in ref:
            obj=pointer(json.loads(raw),"/objects/"+ref["object_sha256"])
            data=base64.b64decode(obj,validate=True);sap.need(sap.digest(data)==ref["object_sha256"],"K02 original object hash")
            val=pointer(json.loads(data),ref["object_json_pointer"])
        if "original" in ref:
            original=ref["original"];q=json.loads(self.bytes("quality"))
            sap.need(part is not None and q["event_refs"].get(part)==original,"K02 original event reference")
            data=base64.b64decode(pointer(json.loads(self.bytes("p08-originals")),"/objects/"+original["payload_sha256"]),validate=True)
            sap.need(sap.digest(data)==original["payload_sha256"],"K02 original payload hash")
            hits=[x for x in (json.loads(l) for l in data.splitlines()) if x["id"]==original["original_event_id"]]
            sap.need(len(hits)==1 and sap.digest(sap.canonical(hits[0]))==original["event_sha256"],"K02 original event hash")
        return val
    def resolve(self,ref):
        self.current();sap.need(ref.get("part_id") in self.records,"K02 knowledge part missing")
        r,actual=self.records[ref["part_id"]];sap.need(actual==ref,"K02 exact knowledge reference")
        values=[self.evidence(e) for e in r["evidence"]]
        for contrast in r["contrasts"]:
            for e in contrast.get("evidence",[]):self.evidence(e)
        return r,values
    def lineage(self,parent):
        self.current();s=self.anchor["source_sha256"]
        sap.need(parent["source_sha256"]==s and parent["build_id"]!=self.anchor["build_id"] and self.auth(s,parent["build_id"],parent["seal_sha256"]) is True,"K02 parent authority")
        p=self.root/s/parent["build_id"]
        sap.need(sap.verify(p,expected_seal=parent["seal_sha256"])==parent["build_id"],"K02 parent seal")
        raw=self.bytes("s04-late-binding");z=json.loads(raw);plan=json.loads(self.bytes("build-plan"))["input_pins"]
        h=sap.digest(raw)
        sap.need(z["format"]=="audio-kg-s04-late-binding/1" and z["source_sha256"]==s and z["parent_build_id"]==parent["build_id"]==plan["s04_parent_build"] and z["parent_seal_sha256"]==parent["seal_sha256"]==plan["s04_parent_seal"] and h==plan["s04_late_binding"] and z["acceptedClaims"]==0,"K02 parent binding")
        db=sap.ro(p/"manifest.sqlite")
        try:
            old={a:v for a,v in db.execute("SELECT id,sha256 FROM artifact")}
            ids={i for i, in db.execute("SELECT id FROM part")}
        finally:db.close()
        sap.need(set(z["preserved_native_parts"])==ids and ids<=set(self.parts) and all(old.get(a)==v==self.assets[a][1] for a,v in z["preserved_assets"].items()),"K02 preserved lineage")
        return dict(parent=parent,successor=self.anchor,binding_sha256=h,preserved_parts=len(ids),preserved_assets=len(z["preserved_assets"]))
    def professional(self):
        z=json.loads(self.bytes("k01-professional"));h=z["projection_sha256"]
        sap.need(sap.digest(self.bytes("song-knowledge"))==h and z["source_sha256"]==self.anchor["source_sha256"] and z["acceptedClaims"]==0 and z["rights"]=="UNKNOWN","K02 professional projection")
        return dict(anchor=self.anchor,artifact_sha256=self.assets["k01-professional"][1],dimensions={k:dict(pointer="/dimensions/"+k,value=v) for k,v in z["dimensions"].items()},plans=[dict(pointer="/plans/"+str(i),value=v) for i,v in enumerate(z["plans"])],acceptedClaims=0)
    def render(self,ref,source,native):
        import s03_interval_assets as intervals
        r,v=self.resolve(ref);sap.need(r["kind"]=="mix_reference" and r["interval"] is not None,"K02 playable mix reference")
        ids=[e["part_id"] for e in r["evidence"] if e["artifact_id"]=="s03-intervals"]
        sap.need(len(ids)==1 and self.parts[ids[0]][2:]==tuple(r["interval"]),"K02 playback part geometry")
        plan=json.loads(self.bytes("build-plan"))["input_pins"]
        sap.need(native.receipt==plan["native_clock"],"K02 exact sealed native PCM receipt")
        raw=self.bytes("s03-relations")
        def auth(b,i):
            self.current();return b==raw and i==ids[0]
        return intervals.render(raw,sap.digest(raw),ids[0],source,native,authorize=auth)

def query(root,members,*,authorize):
    """Typed denominators, complete evidence-backed K01 records and creative views."""
    v=base.build_view(root,members,authorize=authorize);groups=defaultdict(list);observed=defaultdict(set);rows=defaultdict(list);contrasts=[];professional=[]
    sources={m["source_sha256"] for m in members}
    for a in sorted(members,key=lambda x:x["source_sha256"]):
        m=Member(root,a,authorize=authorize);professional.append(m.professional())
        for x,ref in m.records.values():
            m.resolve(ref)
            rows[x["kind"]].append(ref)
            for contrast in x["contrasts"]:
                contrasts.append(dict(ref=ref,kind=contrast["kind"],scope=contrast["scope"],evidence=contrast["evidence"],value={k:v for k,v in contrast.items() if k not in ("kind","scope","evidence")}))
            if x["kind"]=="musical_label_transition" and x["state"]=="CANDIDATE":
                key=typed_key(x);groups[key].append(ref);observed[scope(key)].add(a["source_sha256"])
    patterns=[]
    for key,refs in sorted(groups.items(),key=lambda x:sap.canonical(list(x[0]))):
        support={x["source_sha256"] for x in refs};obs=observed[scope(key)]
        patterns.append(dict(key=list(key),state="CANDIDATE",supporting_sources=sorted(support),other_typed_observed_sources=sorted(obs-support),unassessed_sources=sorted(sources-obs),denominator=len(sources),observed_denominator=len(obs),evidence=refs,verified_counterexamples=[],limits="Typed candidate observation only; absence is not counterexample"))
    out=dict(format="audio-kg-k02-corpus-query/2",membership_view_sha256=v["view_sha256"],members=v["members"],patterns=patterns,records_by_kind=dict(sorted(rows.items())),actual_contrasts=contrasts,professional=professional,work_family="NOT_ASSESSED",acceptedClaims=0)
    return dict(out,query_sha256=sap.digest(sap.canonical(out)))
