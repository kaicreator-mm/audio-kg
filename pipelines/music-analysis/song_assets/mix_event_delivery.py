"""Map actual scoped mix observation into SAP event JSONL candidates.
No new music algorithm, no promotion to verified knowledge, no package seal.
"""
import json
import sap_v2_contract as c
import scoped_delivery as delivery
from jsonschema import Draft202012Validator

NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
def events(raw,anchor,schema,*,authorize):
    blobs=delivery.verify(raw,anchor,authorize=authorize)
    o=json.loads(blobs["observation"]);r=json.loads(blobs["receipt"])
    c.need(r["stage"]=="mix_cpu","mix delivery stage")
    validator=Draft202012Validator(schema);rows={"beats":[],"chords":[],"sections":[]}
    a,z=o["interval"];clock=o["clock"];prov="mix-"+anchor[:24]
    def add(role,kind,lo,hi,state,value,flags):
        c.bounds(lo,hi,clock);c.need(a<=lo<z and (hi is None or lo<hi<=z),"mix event interval")
        row=dict(record_type="event",id=prov+"-"+kind+"-"+str(len(rows[role])),track="mix",
                 kind=kind,start_frame=lo,end_frame=hi,state=state,provenance_id=prov,value=value,quality_flags=flags)
        validator.validate(row);rows[role].append(row)
    if o["status"]=="OBSERVED":
        for i,b in enumerate(o["beats"]):
            add("beats","beat",b,None,"CANDIDATE",dict(index=i,downbeat=None,bar_index=None,bpm=None),["NO_INDEPENDENT_REFERENCE"])
        for x in o["chords"]:
            label=x["label"]
            if label is not None:
                c.need(type(label[0]) is int and 0<=label[0]<12 and label[1] in ("maj","min"),"chord candidate label")
            add("chords","chord",x["start_frame"],x["end_frame"],"CANDIDATE" if label else "AMBIGUOUS",
                dict(label=NAMES[label[0]]+":"+label[1] if label else None,vocabulary="major-minor-triads",
                     score=None,label_state="LABEL" if label else "AMBIGUOUS"),
                ["NO_INDEPENDENT_REFERENCE"] if label else ["ABSTAINED"])
        boundaries=[x["frame"] for x in o["structure"]["boundaries"]]
        if boundaries:
            c.need(boundaries==sorted(set(boundaries)) and all(a<v<z for v in boundaries),"section candidate boundaries")
            spans=[a]+boundaries+[z]
            for lo,hi in zip(spans,spans[1:]):
                add("sections","section",lo,hi,"CANDIDATE",dict(label=None,repeat_group=None,method="chroma-novelty"),
                    ["UNLABELED_BOUNDARY_CANDIDATE"])
    result={}
    for role,rr in rows.items():
        path="events/"+role+".jsonl";c.need(path in c.ROLES[role][2],"role path")
        data=b"".join(c.canonical(x)+b"\n" for x in rr)
        for line in data.splitlines():validator.validate(json.loads(line))
        result[role]=dict(path=path,sha256=delivery.a.digest(data),rows=len(rr),status="PARTIAL",
                          jsonl_utf8=data.decode("utf-8"))
    return c.canonical(dict(format="audio-kg-scoped-mix-event-delivery/1",source_sha256=r["source_sha256"],clock=clock,
                 interval=[a,z],delivery_sha256=anchor,provenance_id=prov,events=result,acceptedClaims=0))
