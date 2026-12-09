"""C03 feedback normalization: proposals, not truth or production adoption.

Legacy routing is exact to the retained Pilot response and explicit ordinal
mapping; never infer a capability from arbitrary natural-language text. New
typed feedback must name an exact catalog capability or registered interface.
"""
import json
from v02_r2_knowledge_context import canonical,sha,require
from v02_r2_semantic_exchange import migrate_legacy,inspect,MODULES
from v02_r2_capability_catalog import feedback_target
PILOT_MANIFEST="821ee40f1b9ebdb050e9511d6518bc3b4debf93088a17405dfbca3aecaabbe52"
PILOT_RETURN="a0d1cb78af919496456dc0f65089fdf0c1dd285f585d4757bf701d28156fdba6"
# Explicit independent local dispositions for the exact immutable legacy return.
# Provider priorities/claims/tests remain verbatim in source-local raw bytes.
POLICIES=(
 ("HARMONY_ABSTENTION",("R82-EVAL-CQT-FIXED-1","R82-EVAL-ADAPTIVE-CQT-1","R82-EVAL-STFT-1"),("CNF_03",),
  "P1","CANDIDATE_REVISE_VALIDATION","Reject forced >=75% chord coverage; compare selective correctness, errors and abstention on independent labeled intervals; wider vocabulary needs its own reference."),
 ("VOCAL_GATE",("R82-EVAL-R6-PYIN-1","R82-EVAL-R6-SPECTRAL-PITCH-1"),("CNF_01",),
  "P1","CANDIDATE_NEEDS_REFERENCE","Compare false vocal activations and recall on independent vocal/nonvocal segments; estimated stems and Gemini listening are not clean-stem truth."),
 ("STRUCTURE_CANDIDATES",("R82-EVAL-WHOLE-RECURRENCE-1","R82-EVAL-R7-NOVELTY-1","R82-EVAL-RECURRENCE-TEMPORAL-1"),("CNF_04",),
  "P1","CANDIDATE_NEEDS_REFERENCE","Compare actual boundaries on independent annotations with predeclared tolerance; do not use provider timestamps as reference truth."),
 ("RHYTHM_HYPOTHESES",("R82-EVAL-LIBROSA-PULSE-1","R82-EVAL-R5-MULTIBAND-PULSE-1"),("CNF_02",),
  "P1","CANDIDATE_REVISE_VALIDATION","Compare multiple tempo levels and onset phase using independent beat annotations; do not force 95.7/191.4, 4/4, or regularize genuine expressive timing."),
 ("EVIDENCE_GEOMETRY",(),("CNF_04",),
  "P1","PARTIAL_ENGINEERING_REMEDIATION","4432 geometry edges are not semantic findings; preserve native IDs and abstention. B03/B04 compression verified separately; no musical accuracy/token/cost claim."),
 ("TAIL_COVERAGE",(),("CNF_05",),
  "P2","PARTIAL_ENGINEERING_REMEDIATION","Measured full-mix acoustic tail is covered in B03, but historical activity/stem/pitch unobserved tail remains. Test each native feature clock and final partial window; do not relabel existing coverage."),
)
INTERFACES={"B03","B04","A03","C01","C04","P02","P06","S03"}
def route(catalog,ids):
    return [{"id":x,"qualification":feedback_target(catalog,x)["qualification"],
             "source_locator":feedback_target(catalog,x)["source_locator"]} for x in ids]

def interval(clock,iv):
    if iv is None:return None
    lo,hi=[round(x*clock["sample_rate_hz"]) for x in iv]
    require(0<=lo<hi<=clock["frame_count"],"feedback native interval")
    return [lo,hi]

def legacy_cards(*,response_raw,legacy_schema,manifest_raw,evidence_raw,timeline_raw,catalog):
    require(sha(response_raw)==PILOT_RETURN and sha(manifest_raw)==PILOT_MANIFEST,"exact legacy pins")
    m=json.loads(manifest_raw);e=json.loads(evidence_raw);t=json.loads(timeline_raw)
    f={x["name"]:x for x in m["files"]}
    for k,b in (("01_EVIDENCE.json",evidence_raw),("02_TIMELINE.json",timeline_raw),("04_OUTPUT_SCHEMA.json",legacy_schema)):
        require(f[k]["sha256"]==sha(b) and f[k]["bytes"]==len(b),"legacy input pin")
    i=e["identity"];clock=t["clock"];source=i["source_sha256"]
    require(i==m["pilot"] and clock==i["native_clock"] and t["pilot_id"]==i["pilot_id"],"legacy source binding")
    ids=list(e["summary"])+[x["id"] for x in e["windows"]]+[x["id"] for rows in t["event_streams"].values() for x in rows]+[x["id"] for x in t["interval_candidates"]]
    migrated=migrate_legacy(response_raw,legacy_schema,task_id=i["pilot_id"],source_sha=source,manifest_sha=PILOT_MANIFEST,clock=clock,
        evidence_ids=ids,expected_sha=PILOT_RETURN,expected_schema_sha=sha(legacy_schema),max_bytes=100000)
    feedback=migrated["unclassified_legacy_feedback"];conflicts=migrated["normalized_candidate"]["conflicts"]
    require(len(feedback)==len(POLICIES)==6 and {x["id"] for x in conflicts}=={"CNF_01","CNF_02","CNF_03","CNF_04","CNF_05"},"legacy feedback inventory")
    s=e["summary"];rels=s["E_REL"];ch=s["E_CHORDS"];stem=s["E_STEM"]["summary"]
    ambiguous=sum(x["value"]["label_state"]=="AMBIGUOUS" for x in t["event_streams"]["chords"])
    require(ambiguous==ch["label_counts"]["ABSTAIN"]==54 and ch["count"]==len(t["event_streams"]["chords"])==73,"chord count evidence")
    require(rels["relations"]==sum(rels["relation_predicate_counts"].values())==4432
        and set(rels["relation_predicate_counts"])=={"contains","overlaps"} and rels["structure_candidates"]==0
        and sum(x["kind"]=="MOTIF" for x in t["interval_candidates"])==52,"geometry evidence")
    require(clock["frame_count"]-stem["feature_interval"][1]==stem["unobserved_tail_frames"]==24768,"tail evidence")
    verified={
        "HARMONY_ABSTENTION":{"windows":73,"abstain":54,"labeled":19,"independent_correctness":"NOT_ASSESSED"},
        "VOCAL_GATE":{"note_candidates":s["E_NOTES"]["count"],"stem_state":s["E_STEM"]["state"],"claimed_leakage":"UNVERIFIED"},
        "STRUCTURE_CANDIDATES":{"structure_candidates":rels["structure_candidates"],"sections_role":s["E_MISSING"]["roles"]["sections"]},
        "RHYTHM_HYPOTHESES":{"beat_candidates":s["E_BEATS"]["count"],"median_gap_bpm":s["E_BEATS"]["median_gap_candidate_bpm"],"meter":"NOT_ASSESSED"},
        "EVIDENCE_GEOMETRY":{"geometry_edges":4432,"semantic_edges_verified":0,"four_beat_reference_windows":52},
        "TAIL_COVERAGE":{"unobserved_feature_tail_frames":24768,"full_mix_acoustic_tail":"SEPARATE_B03_MEASUREMENT_NOT_STEM_COVERAGE"},
    }
    cards=[]
    for n,(policy,targets,conflict_ids,priority,state,validation) in enumerate(POLICIES,1):
        raw=feedback[n-1];refs=raw["evidence_ids"];require(set(refs)<=set(ids),"legacy ref")
        cards.append({"id":"LEGACY-FB-"+str(n),"source_sha256":source,"response_sha256":PILOT_RETURN,
            "raw_locator":"/pipeline_feedback/"+str(n-1),"raw_sha256":sha(canonical(raw)),"provider_priority":raw["priority"],
            "observation_kind":"PROVIDER_HYPOTHESIS_NOT_INDEPENDENT_TRUTH","native_interval":interval(clock,raw["interval_s"]),
            "evidence_ids":refs,"conflict_ids":list(conflict_ids),"topic":policy,"priority":priority,
            "targets":route(catalog,targets),"interface_targets":["B03","B04","S03"] if n==5 else ["P02","B03"] if n==6 else [],
            "disposition":state,"verified_local_facts":verified[policy],"validation":validation,
            "baseline":"FREEZE_EXACT_EXISTING_ROUTE","challenger":"NOT_SELECTED",
            "hypothesis":"candidate improvement from raw proposal; require independent reference",
            "falsifier":"wrong source/clock/reference, no independent quality gain, increased error or unacceptable cost",
            "budget":{"attempts":"NOT_AUTHORIZED","cost":"UNKNOWN"},"adoption":"NOT_AUTHORIZED","actual_validation":"NOT_RUN"})
    out=[]
    for n,x in enumerate(conflicts):
        out.append({"id":x["id"],"source_sha256":source,"response_sha256":PILOT_RETURN,
            "raw_locator":"/conflicts/"+str(n),"raw_sha256":sha(canonical(x)),
            "native_interval":interval(clock,x["interval_s"]),"evidence_ids":x["evidence_ids"],
            "reported_kind":x["kind"],"local_status":"CONFLICT_RETAINED_NOT_TRUTH",
            "card_ids":[c["id"] for c in cards if x["id"] in c["conflict_ids"]]})
    require(all(x["card_ids"] for x in out),"unrouted conflict")
    return {"format":"audio-kg-r2-feedback-cards/1","origin":migrated["origin"],"source_sha256":source,
            "response_sha256":PILOT_RETURN,"catalog_sha256":sha(canonical(catalog)),"cards":cards,"conflicts":out,
            "rejected_criteria":["FORCED_75_PERCENT_CHORD_COVERAGE","GEOMETRY_EDGES_AS_SEMANTIC_TRUTH","PROVIDER_LABELS_AS_INDEPENDENT_REFERENCE"],
            "selected_directions":[],"independent_accuracy":"NOT_ASSESSED","acceptedClaims":0,"dispatch_authorized":False}

def typed_cards(*,raw,source_sha,task_id,request_sha,clock,evidence_ids,response_sha256,max_bytes,catalog):
    """Normalize typed C01 suggestions. Unknown targets remain unresolved, not guessed."""
    inspect(raw,task_id=task_id,source_sha=source_sha,request_sha=request_sha,clock=clock,
        evidence_ids=evidence_ids,expected_sha=response_sha256,max_bytes=max_bytes)
    z=json.loads(raw);cards=[]
    for module in MODULES:
        for n,x in enumerate(z["feedback"][module]["items"]):
            target=x["target"];caps=[];interfaces=[]
            if target in catalog["capabilities"]:caps=route(catalog,[target])
            elif target in INTERFACES:interfaces=[target]
            cards.append({"id":x["id"],"source_sha256":source_sha,"response_sha256":response_sha256,
                "raw_locator":"/feedback/"+module+"/items/"+str(n),"raw_sha256":sha(canonical(x)),
                "module":module,"native_interval":interval(clock,x["interval_s"]),"evidence_ids":x["evidence_ids"],
                "finding_ids":x["finding_ids"],"provider_priority":x["priority"],"priority":"UNTRIAGED",
                "targets":caps,"interface_targets":interfaces,
                "disposition":"CANDIDATE_NEEDS_REVIEW" if caps or interfaces else "UNRESOLVED_TARGET",
                "validation":"PRE_REGISTER_INDEPENDENT_REFERENCE_REQUIRED","budget":{"attempts":"NOT_AUTHORIZED","cost":"UNKNOWN"},
                "adoption":"NOT_AUTHORIZED","actual_validation":"NOT_RUN"})
    return {"format":"audio-kg-r2-feedback-cards/1","origin":"ORIGINAL_V2_CANDIDATE","source_sha256":source_sha,
        "response_sha256":response_sha256,"cards":cards,"conflicts":[{"id":f["id"],"raw_locator":"/conflicts/"+str(n),"raw_sha256":sha(canonical(f)),
             "native_interval":interval(clock,f["interval_s"]),"evidence_ids":f["evidence_ids"],"local_status":"CONFLICT_RETAINED_NOT_TRUTH"} for n,f in enumerate(z["conflicts"])],
        "selected_directions":[],"independent_accuracy":"NOT_ASSESSED","acceptedClaims":0,"dispatch_authorized":False}
