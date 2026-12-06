"""P08 sole normalized candidate event/quality entry, no dispatch or publication.

Input descriptors are frozen by a scoped caller; verification resolves actual
receipt and payload bytes. Original candidates remain separate from selected
normalized events. No independent music truth or production eligibility.
"""
import hashlib,json
from collections import defaultdict
from jsonschema import Draft202012Validator
import sap_v2_contract as c
import pipeline_v2_normalization_quality as q

FORMAT="audio-kg-p08-event-quality/1"
KINDS={"beats":"beat","chords":"chord","sections":"section","notes":"note","activity":"activity","lyrics":"lyric","expression":"expression"}
STATES={"PARTIAL","FAILED","NOT_RUN"}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def resolve(h,read):
    c.need(c.pin(h),"P08 object pin")
    raw=read(h);c.need(isinstance(raw,bytes) and sha(raw)==h,"P08 object bytes")
    return raw

def normalize(plan,anchor,schema,*,read_blob,authorize,verify_receipt):
    """Return canonical report and exact normalized JSONL per selected role.

    verify_receipt(row, receipt_bytes, payload_bytes) must resolve the specific
    upstream adapter/authority. The plan binds source, native clock, candidate
    set, schema, role selection and optional preseal mapping. No generic receipt
    format guessing or new scheduler.
    """
    c.need(sha(plan)==anchor,"P08 plan anchor")
    p=json.loads(plan);c.need(c.canonical(p)==plan,"P08 canonical plan")
    fields={"format","source_sha256","clock","schema_sha256","observations","selected","alignment","preseal","acceptedClaims"}
    v2=p["format"]=="audio-kg-p08-normalization-plan/2"
    c.need(set(p)==(fields|{"numeric","historical_text"} if v2 else fields) and p["format"] in ("audio-kg-p08-normalization-plan/1","audio-kg-p08-normalization-plan/2") and p["acceptedClaims"]==0,"P08 plan format")
    source=p["source_sha256"];clock=p["clock"];c.clock_check(clock)
    c.need(c.pin(source) and p["schema_sha256"]==sha(schema),"P08 source/schema")
    c.need(callable(authorize) and authorize(plan) is True,"P08 current authority")
    validator=Draft202012Validator(json.loads(schema))
    obs=p["observations"];selected=p["selected"]
    c.need(isinstance(obs,list) and len(obs)<=128 and isinstance(selected,dict) and set(selected)<=set(KINDS),"P08 bounded observation set")
    byid={};events={};originals={};coverage=defaultdict(list);total_bytes=0;total_events=0;numeric={}
    numeric_ids=p["numeric"] if v2 else []
    c.need(isinstance(numeric_ids,list) and len(numeric_ids)==len(set(numeric_ids)) and len(numeric_ids)<=128,"P08 numeric selection")
    for row in obs:
        c.need(set(row)=={"id","role","source_sha256","clock","interval","status","reason","receipt_sha256","payload_sha256","method","correlation_group"}
               and isinstance(row["id"],str) and 0<len(row["id"])<=128 and row["id"] not in byid,"P08 observation identity")
        role=row["role"];oid=row["id"]
        c.need(role in c.ROLES and row["source_sha256"]==source and row["clock"]==clock and row["status"] in STATES
               and all(isinstance(row[k],str) and row[k].strip() for k in ("reason","method","correlation_group")),"P08 observation scope")
        interval=row["interval"]
        if interval is not None:
            c.need(isinstance(interval,list) and len(interval)==2 and interval[1] is not None,"P08 bounded interval")
            c.bounds(*interval,clock)
        receipt=resolve(row["receipt_sha256"],read_blob)
        raw=resolve(row["payload_sha256"],read_blob) if row["payload_sha256"] is not None else None
        c.need(row["status"]=="PARTIAL" or raw is None,"P08 inactive payload")
        c.need(row["status"]!="PARTIAL" or raw is not None,"P08 missing partial payload")
        c.need(callable(verify_receipt) and verify_receipt(row,receipt,raw) is True,"P08 unresolved receipt")
        byid[oid]=row;rr=[];seen=set()
        total_bytes+=len(raw) if raw is not None else 0
        c.need(total_bytes<=64*1024**2,"P08 aggregate payload bound")
        if role in KINDS and raw is not None:
            c.need(interval is not None and len(raw)<=16*1024**2,"P08 event interval/size")
            for line in raw.splitlines():
                x=json.loads(line);c.canonical(x)
                validator.validate(x)
                c.need(x["record_type"]=="event" and x["kind"]==KINDS[role] and x["state"] in ("CANDIDATE","MEASURED","AMBIGUOUS"),"P08 event kind/state")
                lo,hi=x["start_frame"],x["end_frame"];c.bounds(lo,hi,clock)
                c.need(interval[0]<=lo<interval[1] and (hi is None or hi<=interval[1]),"P08 event outside observation")
                c.need(x["id"] not in seen,"P08 duplicate original event")
                seen.add(x["id"]);rr.append(x);total_events+=1
                c.need(total_events<=100000,"P08 aggregate event bound")
            c.need(len(rr)<=100000,"P08 event count")
        if oid in numeric_ids:
            c.need(row["status"]=="PARTIAL" and raw is not None,"P08 numeric selected state")
            numeric[oid]=q.numeric(role,raw,interval,clock)
        events[oid]=rr
        originals[oid]=dict(payload_sha256=row["payload_sha256"],receipt_sha256=row["receipt_sha256"],method=row["method"],correlation_group=row["correlation_group"],interval=interval,status=row["status"],reason=row["reason"],role=role,event_count=len(rr))
        coverage[role].append(oid)
    c.need(set(numeric)==set(numeric_ids),"P08 numeric observation identity")
    historical=None
    if v2 and p["historical_text"] is not None:
        h=p["historical_text"];c.need(set(h)=={"map_sha256","review_id","adaptation_id"},"P08 historical text fields")
        raw=resolve(h["map_sha256"],read_blob);historical=json.loads(raw)
        c.need(c.canonical(historical)==raw and historical["format"]=="audio-kg-p08-original-text-evidence/1" and historical["source_sha256"]==source and historical["clock"]==clock and historical["audio_access"]=="NOT_USED" and historical["later_evidence_can_replace"] is False and historical["acceptedClaims"]==0,"P08 historical scope")
        for role in ("review","adaptation"):
            oid=h[role+"_id"];c.need(oid in byid and byid[oid]["role"]==role and byid[oid]["interval"] is None and byid[oid]["payload_sha256"]==historical[role+"_sha256"] and byid[oid]["receipt_sha256"]==historical["report_sha256"],"P08 historical child binding")
        receipt=resolve(historical["report_sha256"],read_blob)
        c.need(verify_receipt({"role":"historical_text_map","source_sha256":source,"clock":clock},receipt,raw) is True,"P08 historical mapping authority")
    # Technical alignment is not a claim of musical alignment or source truth.
    alignment=p["alignment"]
    if alignment is not None:
        c.need(set(alignment)=={"receipt","mapping_sha256","receipt_blob_sha256"},"P08 alignment fields")
        ar=alignment["receipt"];raw=resolve(alignment["receipt_blob_sha256"],read_blob)
        mapping=resolve(alignment["mapping_sha256"],read_blob)
        c.need(c.canonical(ar)==raw and ar["mapping_sha256"]==sha(mapping)
               and ar["receipt_sha256"]==sha(c.canonical({k:v for k,v in ar.items() if k!="receipt_sha256"})),"P08 alignment bytes")
        c.technical_alignment(ar,source,clock,{"prepare","demucs"},lambda x:verify_receipt({"role":"technical_alignment","source_sha256":source,"clock":clock},raw,mapping) is True)
    # Snapshot-supplied keys are immutable, later keys never satisfy old refs.
    pre=p["preseal"];mapping=None
    if pre is not None:
        c.need(set(pre)=={"snapshot_sha256","supplied","later"},"P08 preseal fields")
        snap=resolve(pre["snapshot_sha256"],read_blob);s=c.load_snapshot(snap)
        c.need(s["source_sha256"]==source and s["clock"]==clock,"P08 snapshot source")
        c.need(verify_receipt({"role":"preseal_snapshot","source_sha256":source,"clock":clock},snap,None) is True,"P08 preseal authority")
        mapping=c.evidence_map(snap,pre["supplied"],pre["later"])
        for group in ("supplied","later"):
            for k,v in mapping[group].items():
                oid=v["observation_id"]
                c.need(oid in byid and byid[oid]["status"]=="PARTIAL" and byid[oid]["payload_sha256"]==v["sha256"],"P08 evidence locator unresolved")
                if group=="supplied":
                    original=s["evidence"][k];receipt=resolve(byid[oid]["receipt_sha256"],read_blob)
                    c.need(verify_receipt({"role":"preseal_locator","source_sha256":source,"clock":clock,"key":k,"original":original,"observation":byid[oid]},receipt,resolve(v["sha256"],read_blob)) is True,"P08 original locator authority")
        c.need(not set(mapping["later"]) & set(s["unavailable"]),"P08 later evidence shadows unavailable key")
        mapping=dict(mapping,snapshot_sha256=pre["snapshot_sha256"],unavailable=s["unavailable"])
    # Only explicitly selected observed inputs produce normalized event files.
    # Alternative or correlated disagreement remains visible, no vote or score.
    normalized={};refs={};conflicts=[]
    for role,ids in sorted(selected.items()):
        c.need(isinstance(ids,list) and ids and len(ids)==len(set(ids)),"P08 selection identity")
        c.need(all(i in byid and byid[i]["role"]==role and byid[i]["status"]=="PARTIAL" for i in ids),"P08 invalid selection")
        out=[]
        for oid in sorted(ids):
            for x in events[oid]:
                nid="p08-"+sha(c.canonical([oid,x["id"],sha(c.canonical(x))]))[:48]
                y=dict(x,id=nid)
                validator.validate(y);out.append(y)
                refs[nid]=dict(observation_id=oid,original_event_id=x["id"],event_sha256=sha(c.canonical(x)),payload_sha256=byid[oid]["payload_sha256"])
        out.sort(key=lambda x:(x["start_frame"],x["end_frame"] or x["start_frame"],x["track"],x["id"]))
        normalized[role]=b"".join(c.canonical(x)+b"\n" for x in out)
    # Compare same-track chord labels on intersecting explicit interval only.
    # Other event types require domain-specific comparators, not generic voting.
    chord_ids=sorted(coverage["chords"]);comparisons=0
    for i,a in enumerate(chord_ids):
        for b in chord_ids[i+1:]:
            aa=[x for x in events[a] if x["value"]["label_state"]=="LABEL" and x["end_frame"] is not None]
            bb=[x for x in events[b] if x["value"]["label_state"]=="LABEL" and x["end_frame"] is not None]
            # Bounded pairwise comparison, reject unbounded candidate combinations.
            comparisons+=len(aa)*len(bb)
            c.need(comparisons<=1000000,"P08 chord comparison bound")
            for x in aa:
                for y in bb:
                    lo=max(x["start_frame"],y["start_frame"]);hi=min(x["end_frame"],y["end_frame"])
                    if lo<hi and x["track"]==y["track"] and x["value"]["vocabulary"]==y["value"]["vocabulary"] and x["value"]["label"]!=y["value"]["label"]:
                        c.need(len(conflicts)<10000,"P08 conflict bound")
                        conflicts.append(dict(role="chords",interval=[lo,hi],observations=[a,b],events=[x["id"],y["id"]],
                            correlation="SHARED_GROUP" if byid[a]["correlation_group"]==byid[b]["correlation_group"] else "INDEPENDENCE_NOT_ESTABLISHED",resolution="UNRESOLVED"))
    roles={}
    for role in sorted(c.ROLES):
        ids=sorted(coverage[role]);states=[byid[i]["status"] for i in ids]
        status="PARTIAL" if "PARTIAL" in states else "FAILED" if "FAILED" in states else "NOT_RUN"
        roles[role]=dict(status=status,observations=ids,selected=sorted(selected.get(role,[])),event_count=sum(len(events[i]) for i in selected.get(role,[])),
                         reason="Scoped evidence; independent fitness not established" if status=="PARTIAL" else "Failed observation retained" if status=="FAILED" else "No selected observation")
    report=dict(format=FORMAT,plan_sha256=anchor,source_sha256=source,clock=clock,status="PARTIAL",roles=roles,
        observations=originals,event_refs=refs,normalized_files={k:dict(sha256=sha(v),bytes=len(v)) for k,v in normalized.items()},
        conflicts=conflicts,alignment=alignment,preseal=mapping,quality=dict(independent_music_accuracy="NOT_ASSESSED",
        production="NOT_QUALIFIED",correlated_agreement="NOT_TRUTH",conflict_comparison_scope="EXPLICIT_OVERLAPPING_SAME_VOCABULARY_CHORD_LABELS_ONLY"),acceptedClaims=0)
    if v2:
        c.need(not coverage["quality"],"P08 quality role is derived, not an input override")
        report["roles"]["quality"]=dict(status="PARTIAL",observations=[],selected=[],event_count=0,reason="Normalized technical quality; independent accuracy not assessed")
        report["numeric_quality"]=numeric
        report["event_coverage"]={oid:q.event_coverage(events[oid]) for oid in sorted(byid) if byid[oid]["role"] in KINDS}
        report["historical_text"]=historical
    return c.canonical(report),normalized

def readback(plan,anchor,schema,report,files,**kwargs):
    c.need(normalize(plan,anchor,schema,**kwargs)==(report,files),"P08 normalized readback drift")
    return json.loads(report)
