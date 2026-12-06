"""K01 source-bound song knowledge projection; existing KG is advisory only.

Reopen authenticated S03/P08 stages, use exact source-local evidence, and
retain missing semantics. No authoritative claim admission or rights grant.
"""
import json,pathlib,base64
import sap
import sap_v2_contract as c
import s03_indexed_successor as s03
import k01_professional_view as professional
from pipeline_v2_normalize import sha
from knowledge_consumption import runtime,discovery
from knowledge_consumption.compile_overlay import LANGS

POLICY={
 "decoded_peak":("production",("K09-CL-MP16@1","K09-CL-MP40@1")),
 "pitch_window_coverage":("vocal_pitch",("K10-CL-EV03@1",)),
 "timbre_window_coverage":("vocal_pitch",("K09-CL-MP08@1",)),
 "chord_candidate_coverage":("harmony_structure",("K10-CL-EV07@1","K01-CL-05-05-01@1")),
 "mix_reference":("separation",("K08-CL-DA22@1","K08-CL-DA23@1")),
}
def advisory(bundle,kind):
    """Conservative language-unknown intersection of existing discovery.
    Not a language identification, actual rule satisfaction or admission.
    """
    task,roots=POLICY[kind];visible=None;states={}
    for lang in sorted(LANGS):
        d=discovery.discover(bundle,task,lang)
        q=discovery.resolve_roots(bundle,list(roots),lang)
        common=set(d["review_refs"])&set(q["review_refs"])
        visible=common if visible is None else visible&common
        for i in common:
            c.need(q["claim_states"][i]=="INSUFFICIENT_EVIDENCE","K01 advisory state")
    visible=visible or set()
    # Only retain dependency-closed exact revisions.
    changed=True
    while changed:
        keep={i for i in visible if set(bundle["claims"][i]["requires"])<=visible}
        changed=keep!=visible;visible=keep
    out=[]
    for i in sorted(visible):
        claim=bundle["claims"][i]
        neg=next((v["view"] for v in claim["cases"] if v["view"]["direction"]=="FORWARD" and v["view"]["polarity"]=="NEGATIVE"),None)
        out.append(dict(claim_ref=i,state="INSUFFICIENT_EVIDENCE",condition=claim["context"]["condition"],requires=claim["requires"],
            scope="ADVISORY_LANGUAGE_UNKNOWN_NOT_SONG_TRUTH",negative_case=None if neg is None else dict(case_ref=neg["id"]+"@"+str(neg["revision"]),evidence_kind=neg["evidenceKind"],scope="SYNTHETIC_EXPECTED_NOT_SONG_OBSERVATION")))
    return out

def derive(parent,stage,contract,plan_sha,report_sha,bundle_sha,producer_sha,*,authorize,verify_receipt):
    parent,stage,contract=map(pathlib.Path,(parent,stage,contract))
    checked=s03.readback(parent,stage,contract,plan_sha,report_sha,bundle_sha,producer_sha,authorize=authorize,verify_receipt=verify_receipt)
    report=sap.read_json(stage/"quality.json");intervals=sap.read_json(stage/"evidence/s03-relations.json")
    source=report["source_sha256"];clock=report["clock"];bundle=runtime.load()
    stage_roles=c.read_indexed_output(stage,None)["roles"]
    db=sap.ro(stage/"manifest.sqlite")
    try:
        assets={i:(p,h) for i,p,h in db.execute("SELECT id,path,sha256 FROM artifact")}
        parts={i:(a,lo,hi) for i,a,lo,hi in db.execute("SELECT id,artifact_id,start_frame,end_frame FROM part")}
    finally:db.close()
    rows=[];links={}
    def ref(a,pointer=None,part=None):
        path,h=assets[a];c.need(c.file_sha(sap.safe(stage,path))==h,"K01 actual artifact")
        if part is not None:c.need(part in parts and parts[part][0]==a,"K01 actual part")
        return dict(artifact_id=a,artifact_sha256=h,json_pointer=pointer,part_id=part)
    def add(kind,state,scope,value,evidence,limits,contrasts=None,rule=None):
        c.need(state in ("MEASURED_SCOPE","CANDIDATE","MISSING") and evidence and isinstance(limits,list) and limits,"K01 fact scope")
        if scope is not None:c.bounds(*scope,clock)
        # Stable local ID does not depend on final seal, index build or producer.
        i="k01-"+sha(c.canonical([source,kind,scope,value,evidence]))[:48]
        rows.append(dict(id=i,kind=kind,state=state,interval=scope,value=value,evidence=evidence,contrasts=contrasts or [],limits=limits,acceptedClaims=0))
        if rule:links[i]=advisory(bundle,rule)
    for oid,q in sorted(report["numeric_quality"].items()):
        role=report["observations"][oid]["role"]
        evidence=[ref(role),ref("quality","/numeric_quality/"+oid)]
        if role=="acoustic":
            add("decoded_peak","MEASURED_SCOPE",q["scope"],dict(peak_linear=q["peak_linear"],samples_above_full_scale=q["samples_above_full_scale"],windows=q["windows"]),evidence,
                ["Decoded float samples only; not true peak, clipping origin, headroom or mastering quality"],rule="decoded_peak")
        elif role in ("pitch","timbre"):
            add(role+"_window_coverage","MEASURED_SCOPE",q["scope"],dict(windows=q["windows"],valid_windows=q["valid_windows"],abstained_windows=q["abstained_windows"],valid_window_frames=q["valid_frames"]),evidence,
                ["Validity-mask count, not independent accuracy, voicing duration, singer identity or technique"],
                contrasts=[dict(kind="ACTUAL_ABSTENTION",windows=q["abstained_windows"],evidence=evidence,scope="LIMITS_VALID_WINDOW_COVERAGE_NOT_NEGATIVE_MUSIC_TRUTH")] if q["abstained_windows"] else [],rule=role+"_window_coverage")
    for oid,q in sorted(report["event_coverage"].items()):
        o=report["observations"][oid]
        if o["role"]=="chords":
            add("chord_candidate_coverage","CANDIDATE",o["interval"],q,[ref("chords"),ref("quality","/event_coverage/"+oid)],
                ["Candidate label coverage, not chord accuracy, harmonic function or key"],rule="chord_candidate_coverage")
    for x in intervals["intervals"]:
        i=x["id"];c.need(parts[i]==("s03-intervals",x["start_frame"],x["end_frame"]),"K01 interval part geometry")
        add("mix_reference","CANDIDATE",[x["start_frame"],x["end_frame"]],dict(kind=x["kind"],track=x["track"],recipe=x["recipe"],quality=x["quality"]["status"]),
            [ref("s03-intervals",part=i),ref("s03-relations","/evidence/"+i)],["Virtual mix reference only; not isolated voice, loop, musical motif or verified phrase"],rule="mix_reference")
    # Preserve actual historical text candidates and original card identities.
    hist=report.get("historical_text")
    if hist is not None:
        archive=sap.read_json(stage/"evidence/p08-originals.json")["objects"]
        cards={x["card_id"]:x for x in hist["supplied_cards"]}
        for role,key,kind in (("review","findings","finding"),("adaptation","plans","plan")):
            h=hist[role+"_sha256"];raw=base64.b64decode(archive[h],validate=True)
            c.need(sha(raw)==h,"K01 historical object pin")
            obj=json.loads(raw)
            for j,item in enumerate(obj[key]):
                refs=[x for x in hist["references"] if x["kind"]==kind and x["owner"]==item["id"]]
                c.need(refs and all(x["card_id"] in cards for x in refs),"K01 historical reference")
                ev=[dict(**ref("p08-originals"),object_sha256=h,object_json_pointer="/"+key+"/"+str(j)),ref("quality","/historical_text")]
                add("historical_"+kind,"CANDIDATE",None,dict(original=item,original_cards=[dict(relation=x["relation"],card=cards[x["card_id"]]) for x in refs]),ev,
                    ["Original retained text-task candidate; audio NOT_USED, provider attestation unresolved, no independent correctness or new usage permission"])
    # Selected normalized candidates only; retain every original event reference.
    events=[]
    for role in ("chords","notes"):
        if role not in report["normalized_files"]:continue
        path,h=assets[role];raw=sap.safe(stage,path).read_bytes()
        c.need(sha(raw)==h==report["normalized_files"][role]["sha256"],"K01 sequence artifact pin")
        for line in raw.splitlines():
            x=json.loads(line);i=x["id"];orig=report["event_refs"][i]
            c.need(parts[i]==(role,x["start_frame"],x["end_frame"]) and x["end_frame"] is not None,"K01 sequence locator")
            events.append(dict(x,observation_id=orig["observation_id"],artifact_id=role))
    c.need(len(events)<=12000,"K01 sequence budget")
    byid={x["id"]:x for x in events}
    for x in professional.sequence(events):
        ids=(x["from_record"],x["to_record"])
        evidence=[dict(**ref(byid[i]["artifact_id"],part=i),original=report["event_refs"][i]) for i in ids]
        add("musical_label_transition","CANDIDATE",x["interval"],x,evidence,
            ["Adjacent labels from same original observation; no harmonic function, key, independent pitch truth or verified melody"],
            rule="chord_candidate_coverage" if x["kind"]=="CHORD_LABEL_TRANSITION" else "pitch_window_coverage")
    # Explicit repeat groups only; preserve absence without guessing repetition.
    for x in intervals["structure_candidates"]:
        ids=(x["from_record"],x["to_record"])
        add("repeat_group_candidate","CANDIDATE",None,x,[ref("sections",part=i) for i in ids],
            ["Upstream explicit repeat-group candidate, not independently verified musical recurrence"])
    # Preserve actual disagreement without claiming a winner.
    for i,x in enumerate(report["conflicts"]):
        add("candidate_conflict","CANDIDATE",x["interval"],dict(correlation=x["correlation"],resolution=x["resolution"]),
            [ref("quality","/conflicts/"+str(i))],["Disagreement is not a correctness judgment"])
    for role,v in sorted(report["roles"].items()):
        # An upstream P08 absence is not a current S03 absence. Preserve
        # lineage without emitting contradictory current knowledge records.
        if v["status"] in ("FAILED","NOT_RUN") and stage_roles[role]["status"] in ("FAILED","NOT_RUN") and role!="song_knowledge":
            add("missing_"+role,"MISSING",None,dict(status=stage_roles[role]["status"],reason=v["reason"],scope="P08_AND_S03_MISSING"),[ref("quality","/roles/"+role)],
                ["Missing observation does not mean musical absence"])
    c.need(len(rows)<=1024 and len({x["id"] for x in rows})==len(rows),"K01 bounded unique facts")
    return c.canonical(dict(format="audio-kg-k01-song-knowledge/1",source_sha256=source,clock=clock,source_language=None,
        p08_plan_sha256=plan_sha,p08_report_sha256=report_sha,s03_bundle_sha256=bundle_sha,parent_build_id=checked["build_id"],
        kg_overlay_sha256=bundle["sha256"],kg_base=bundle["base"],kg_tree=bundle["tree"],
        records=sorted(rows,key=lambda x:x["id"]),kg_links=links,
        upstream_role_states={role:dict(p08=v["status"],s03=stage_roles[role]["status"]) for role,v in sorted(report["roles"].items())},rights="UNKNOWN",independent_accuracy="NOT_ASSESSED",
        knowledge_admission="NONE",status="PARTIAL",acceptedClaims=0))

def readback(raw,*args,**kwargs):
    c.need(derive(*args,**kwargs)==raw,"K01 projection drift")
    return json.loads(raw)
