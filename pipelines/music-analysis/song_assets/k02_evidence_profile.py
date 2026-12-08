"""V02-R1 C01: a derived eleven-dimension view over the canonical K02 Member.

The original SAP, K01 and K02 wire formats stay unchanged. This consumer
resolves the original evidence before exposing a technical/professional
candidate; it does not supply a new knowledge store, truth or usage right.
"""
import json
import sap
import k02_corpus_consume as k02

DIMENSIONS=("composition","harmony","rhythm","lyrics","lyric_melody","vocal",
            "arrangement","structure","production","style","overall")
# Mapping is intentionally conservative: mix pitch, spectral features and
# interval references cannot establish vocal melody, instrumentation or style.
TECHNICAL={"decoded_peak":"production","chord_candidate_coverage":"harmony",
           "repeat_group_candidate":"structure","mix_reference":"overall",
           "pitch_window_coverage":"overall","timbre_window_coverage":"overall"}
MISSING={"lyrics":("lyrics",),"notes":("lyric_melody",),"pitch":("lyric_melody",),
         "stem_vocals":("lyric_melody","vocal"),"beats":("rhythm",),
         "chords":("harmony",),"sections":("structure",),"activity":("arrangement",),
         "stem_bass":("arrangement",),"stem_drums":("arrangement",),
         "stem_other":("arrangement",),"acoustic":("production",),
         "production":("production",),"review":DIMENSIONS,"adaptation":("overall",)}
def technical_dimension(record):
    kind=record["kind"]
    if kind=="musical_label_transition":
        typ=record["value"]["kind"]
        sap.need(typ in ("CHORD_LABEL_TRANSITION","NOTE_LABEL_TRANSITION"),"C01 transition kind")
        return "harmony" if typ=="CHORD_LABEL_TRANSITION" else "overall"
    return TECHNICAL.get(kind)

def original_links(ids, mapping):
    sap.need(isinstance(ids,list) and bool(ids) and len(ids)==len(set(ids)) and all(x in mapping for x in ids),"C01 original finding IDs")
    return [mapping[x] for x in ids]

def build_member(member):
    original=member.professional()
    sap.need(set(original["dimensions"])==set(DIMENSIONS) and original["acceptedClaims"]==0,
             "C01 professional dimensions")
    dimensions={d:dict(professional_state=original["dimensions"][d]["value"]["state"],
                       professional_findings=[],technical_evidence=[],missing_roles=[],
                       conflicts=[],scope="SOURCE_BOUND_CANDIDATES",
                       independent_accuracy="NOT_ASSESSED") for d in DIMENSIONS}
    records={}
    missing=[]
    playback=[]
    unclassified=[]
    for key,(row,ref) in sorted(member.records.items()):
        actual,values=member.resolve(ref)
        sap.need(actual==row and key==row["id"] and row["acceptedClaims"]==0 and
                 row["state"] in ("MEASURED_SCOPE","CANDIDATE","MISSING"),"C01 evidence record")
        records[key]=(row,ref,values)
        entry=dict(record=ref,kind=row["kind"],state=row["state"],native_interval=row["interval"],
                   value=row["value"],original_evidence=row["evidence"],limits=row["limits"],
                   contrasts=row["contrasts"])
        sap.need(bool(entry["original_evidence"]) and bool(entry["limits"]),"C01 record limits/evidence")
        if row["kind"].startswith("missing_"):
            sap.need(row["state"]=="MISSING","C01 missing state")
            role=row["kind"][8:]
            missing.append(entry)
            for d in MISSING.get(role,()):
                dimensions[d]["missing_roles"].append(dict(role=role,record=ref,
                                                            reason=row["value"]))
        elif row["kind"]=="candidate_conflict":
            sap.need(row["state"]=="CANDIDATE","C01 conflict state")
            dimensions["overall"]["conflicts"].append(entry)
        else:
            d=technical_dimension(row)
            if d:
                sap.need(row["state"]!="MISSING","C01 technical state")
                dimensions[d]["technical_evidence"].append(entry)
                if row["kind"]=="mix_reference":
                    sap.need(row["interval"] is not None and
                             any(e["artifact_id"]=="s03-intervals" and e.get("part_id")
                                 for e in row["evidence"]),"C01 native listening locator")
                    playback.append(dict(record=ref,state="REFERENCE_ONLY_NOT_RENDERED",
                                         native_interval=row["interval"],limits=row["limits"]))
            elif row["kind"] not in ("historical_finding","historical_plan"):
                unclassified.append(entry)
    finding_ids=set()
    original_finding_ids={}
    for d in DIMENSIONS:
        v=original["dimensions"][d]["value"]
        sap.need(v["state"]==("CANDIDATE_ONLY" if v["findings"] else "NO_RETAINED_FINDING"),
                 "C01 professional state")
        for f in v["findings"]:
            key=f["record_id"]
            sap.need(key in records and key not in finding_ids,"C01 finding record identity")
            row,ref,values=records[key]
            o=row["value"]["original"]
            sap.need(row["kind"]=="historical_finding" and row["state"]=="CANDIDATE" and
                     o["dimension"]==d and o["statement"]==f["statement"] and
                     o["kind"]==f["kind"] and o["epistemic"]==f["epistemic"] and
                     o["limitations"]==f["limitations"] and row["value"]["original_cards"]==f["original_evidence"] and
                     o in values,"C01 original finding evidence")
            sap.need(o["id"] not in original_finding_ids,"C01 duplicate original finding ID")
            original_finding_ids[o["id"]]=key
            finding_ids.add(key)
            dimensions[d]["professional_findings"].append(dict(f,record=ref,
                original_record_evidence=row["evidence"],scope="RETAINED_TEXT_CANDIDATE",
                independent_accuracy="NOT_ASSESSED"))
    sap.need(finding_ids=={k for k,(r,_,_) in records.items() if r["kind"]=="historical_finding"}, "C01 incomplete finding projection")
    plans=[];plan_ids=set()
    for p in original["plans"]:
        v=p["value"];key=v["record_id"]
        sap.need(key in records and key not in plan_ids and v["execution_state"]=="BLOCKED_UNQUALIFIED"
                 and set(v["finding_record_ids"])<=finding_ids and bool(v["finding_record_ids"]),
                 "C01 adaptation finding linkage")
        row,ref,values=records[key];o=row["value"]["original"]
        sap.need(row["kind"]=="historical_plan" and row["state"]=="CANDIDATE" and o in values and
                 v["kind"]==o["kind"] and v["target_language"]==o["target_language"] and
                 v["original_readiness"]==o["readiness"] and
                 v["original_required_inputs"]==o["required_inputs"] and
                 v["original_controls"]==o["controls"] and v["original_changes"]==o["changes"] and
                 v["original_evidence"]==row["value"]["original_cards"] and
                 v["finding_record_ids"]==original_links(o["review_finding_ids"],original_finding_ids),"C01 original adaptation evidence")
        plan_ids.add(key)
        plans.append(dict(v,record=ref,original_record_evidence=row["evidence"]))
    sap.need(plan_ids=={k for k,(r,_,_) in records.items() if r["kind"]=="historical_plan"},"C01 incomplete adaptation projection")
    # Never infer professional completeness or runnable adaptation from
    # the presence of technical data or historical proposals.
    out=dict(format="audio-kg-k02-evidence-profile/1",anchor=original["anchor"],
             clock=member.member["clock"],dimensions=dimensions,missing_records=missing,unclassified_records=unclassified,
             listening_references=playback,plans=plans,plan_status="RETAINED_BLOCKED_CANDIDATES" if plans else "INSUFFICIENT_EVIDENCE",
             rights="UNKNOWN",independent_accuracy="NOT_ASSESSED",acceptedClaims=0)
    return dict(out,profile_sha256=sap.digest(sap.canonical(out)))

def profile(root,anchor,*,authorize):
    """Read an authorized current sealed SAP; derived view only."""
    m=k02.Member(root,anchor,authorize=authorize)
    db=sap.ro(m.path/"manifest.sqlite")
    try:
        roles=json.loads(db.execute("SELECT summary_json FROM package").fetchone()[0])["sap_v2_output"]["roles"]
        sap.need(all(x[0]=="UNKNOWN" for x in db.execute("SELECT status FROM rights")),"C01 no rights escalation")
    finally:db.close()
    z=build_member(m);z.pop("profile_sha256")
    z["roles"]=roles
    return dict(z,profile_sha256=sap.digest(sap.canonical(z)))

def readback(root,anchor,view,*,authorize):
    actual=profile(root,anchor,authorize=authorize)
    sap.need(actual==view,"C01 profile drift")
    return actual

