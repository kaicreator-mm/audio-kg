"""K01 professional read-only views and bounded musical candidate relations.

Separate technical sequence relations from harmonic function, melodic truth and
generation readiness. No provider, new KG store, execution or rights grant.
"""
import collections,json
import sap_v2_contract as c
from pipeline_v2_normalize import sha

def sequence(events):
    """Only consecutive records from one track/one observation, no gap bridging.
    Retain unknowns as barriers, do not choose among overlapping candidates."""
    groups=collections.defaultdict(list)
    for x in events:
        c.need(x["kind"] in ("chord","note"),"K01 sequence kind")
        groups[(x["kind"],x["track"],x["observation_id"])].append(x)
    out=[]
    for (kind,track,oid),rr in sorted(groups.items()):
        rr.sort(key=lambda x:(x["start_frame"],x["end_frame"],x["id"]))
        if any(a["end_frame"]>b["start_frame"] for a,b in zip(rr,rr[1:])):continue
        for a,b in zip(rr,rr[1:]):
            if a["end_frame"]!=b["start_frame"] or any(x["state"]!="CANDIDATE" for x in (a,b)):continue
            av,bv=a["value"],b["value"]
            if kind=="chord":
                if av["label_state"]!="LABEL" or bv["label_state"]!="LABEL" or av["vocabulary"]!=bv["vocabulary"]:continue
                value=dict(from_label=av["label"],to_label=bv["label"],vocabulary=av["vocabulary"])
                relation="CHORD_LABEL_TRANSITION"
            else:
                if av["midi"] is None or bv["midi"] is None:continue
                value=dict(from_midi=av["midi"],to_midi=bv["midi"],delta_semitones=bv["midi"]-av["midi"])
                relation="NOTE_LABEL_TRANSITION"
            out.append(dict(kind=relation,track=track,observation_id=oid,from_record=a["id"],to_record=b["id"],
                interval=[a["start_frame"],b["end_frame"]],value=value,state="CANDIDATE",
                scope="ADJACENT_CANDIDATE_LABELS_NOT_FUNCTION_OR_VERIFIED_MELODY"))
    return out

def professional(z):
    """Deterministic view of original proposals; no readiness upgrade."""
    c.need(z["acceptedClaims"]==0 and z["status"]=="PARTIAL" and z["rights"]=="UNKNOWN" and z["knowledge_admission"]=="NONE","K01 professional scope")
    rr=z["records"];findings={};plans=[];findids={}
    for x in rr:
        if x["kind"]=="historical_finding":
            o=x["value"]["original"];c.need(o["id"] not in findids,"K01 duplicate finding")
            findids[o["id"]]=x["id"]
            findings.setdefault(o["dimension"],[]).append(dict(record_id=x["id"],kind=o["kind"],epistemic=o["epistemic"],
                statement=o["statement"],scope="RETAINED_TEXT_CANDIDATE",original_evidence=x["value"]["original_cards"],limitations=o["limitations"]))
    for x in rr:
        if x["kind"]!="historical_plan":continue
        o=x["value"]["original"];c.need(all(i in findids for i in o["review_finding_ids"]),"K01 original finding links")
        # Do not turn historical PROPOSED into runnable authorization.
        required=["CURRENT_DERIVATIVE_RIGHTS","QUALIFIED_GENERATION_INPUTS"]
        if o["kind"]=="CROSS_LANGUAGE_COVER":required+=["VERIFIED_SOURCE_TEXT","QUALIFIED_LYRIC_MELODY_ALIGNMENT","TARGET_LANGUAGE_SINGABILITY_REVIEW"]
        plans.append(dict(record_id=x["id"],kind=o["kind"],target_language=o["target_language"],original_readiness=o["readiness"],
            execution_state="BLOCKED_UNQUALIFIED",missing_current_requirements=required,original_required_inputs=o["required_inputs"],
            finding_record_ids=[findids[i] for i in o["review_finding_ids"]],original_controls=o["controls"],original_changes=o["changes"],
            original_evidence=x["value"]["original_cards"],scope="RETAINED_PROPOSAL_NOT_EXECUTION"))
    dimensions=("composition","harmony","rhythm","lyrics","lyric_melody","vocal","arrangement","structure","production","style","overall")
    return dict(format="audio-kg-k01-professional-view/1",source_sha256=z["source_sha256"],projection_sha256=sha(c.canonical(z)),
        dimensions={d:dict(state="CANDIDATE_ONLY" if d in findings else "NO_RETAINED_FINDING",findings=findings.get(d,[])) for d in dimensions},
        plans=plans,independent_accuracy="NOT_ASSESSED",rights="UNKNOWN",acceptedClaims=0)
