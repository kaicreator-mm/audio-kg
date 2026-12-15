"""D01 fixed-slot engineering delivery and E01 feedback consumer.
No audio access, automatic adoption, quality assertion, or execution authority.
"""
import json,hashlib
from pathlib import Path
from . import r48_experience as ex

SCOPE="PRIVATE_DETERMINISTIC_NON_ML_DSP_TEST_MEDIA_ONLY"
ROUTE="E08_LINKED_UNIFORM_GAIN"
DELTA="docs/architecture/v020/v02/r4.8/implementation/D01-DELIVERY-FEEDBACK.json"
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def make(a,source,code,receipts):
    need(a["generation"]==2 and a["state"]=="ACTIVE" and a["g_first_dev_roster"]["scope"]==SCOPE,"SCOPE")
    need(a["g_first_c01_baseline"]["actual_e"]==5 and a["g_first_c02_adaptive"]["actual_r"]==5 and a["g_first_c03_optimization"]["state"]=="ACCEPT_SCOPED_EVIDENCED_NO_CHANGE","PREREQUISITES")
    need(set(code)=={"E","R","C03"} and all(ex.pin(v["sha256"]) for v in code.values()),"IMPLEMENTATION")
    need(set(receipts)=={"H","C03"} and all(ex.pin(v["sha256"]) for v in receipts.values()),"RECEIPT")
    slots=[];events=[];groups=[];grants=a["r48_selected_batch_policy"]["grants"]
    need(len(grants)==10,"GRANT_COUNT")
    for i,s in enumerate(a["g_first_dev_roster"]["slots"]):
        fam=f"R48-DEV-{i+1:02}"
        need(s["family"]==fam and s["h_status"]=="RESTRICTED","ROSTER")
        n=s["frames"];g=a["g_first_generation_binding"]["rows"][i];m=a["g_first_b02_protection"]["rows"][i];d=a["g_first_c03_optimization"]["rows"][i]
        need(g["slot"]==fam+"-G" and g["actual_raw_sha256"]==s["g_raw_sha256"] and g["actual_pcm_sha256"]==s["g_pcm_sha256"] and g["actual_clock"]==s["g_clock"] and g["h_comparison"]=="UNCOMPARABLE","G_BINDING")
        need(m["source"]["source_sha256"]==s["g_raw_sha256"] and m["source"]["pcm_sha256"]==s["g_pcm_sha256"] and m["technical_clock"]==s["g_clock"] and m["reconciled"]["protected"]==[[0,n]] and not m["reconciled"]["editable"] and m["map_sha256"]==d["map_sha256"],"MAP")
        slots.append(dict(slot=fam+"-H",status="SOURCE_RESTRICTED",provider_sha256=s["h_provider_sha256"],actual_raw_sha256=None,pcm_sha256=None,clock=None,protection_map=None,comparison="UNCOMPARABLE",subjective=None,negative="COMMERCIAL_REFERENCE_NOT_ADMITTED",receipt=a["g_first_dev_roster"]["receipt"]))
        slots.append(dict(slot=fam+"-G",status="ORIGINAL_VERIFIED",actual_raw_sha256=s["g_raw_sha256"],pcm_sha256=s["g_pcm_sha256"],clock=s["g_clock"],frames=n,protection_map=m["map_sha256"],protected=[[0,n]],editable=[],comparison="EXPRESSION_ONLY_PRODUCER_H_UNCOMPARABLE",subjective=None,linguistic_correctness=None,receipt=a["g_first_generation_binding"]["receipt"]))
        events.append(dict(slot=fam+"-H",route="SOURCE_ADMISSION_H",source_sha256=None,implementation_sha256=None,recipe_sha256=None,receipt_sha256=receipts["H"]["sha256"],version=source["product"],parameters=None,cost_seconds=None,result="HOLD",negative="COMMERCIAL_REFERENCE_NOT_ADMITTED",scope="DEV_UNREVIEWED"))
        for arm in ("E","R"):
            v=grants[fam+"-"+arm];o=v["outcome"];rb=v["artifact_readback"];r=v["recipe"]
            need(v["state"]=="CONSUMED" and v["remaining_candidates"]==0 and o["state"]=="COMMITTED_PRIVATE_CANDIDATE" and rb["status"]=="PRIVATE_ARTIFACT_READBACK_PASS","TERMINAL")
            need(v["version_head"]==code[arm]["version"] and v["code_pins"]["adapter"]==code[arm]["blob"],"CODE_PIN")
            need(o["source_sha256"]==rb["source_sha256"]==s["g_raw_sha256"] and o["pcm_sha256"]==s["g_pcm_sha256"] and o["clock_id"]==s["g_clock"] and o["frames"]==n and o["rate"]==44100 and o["channels"]==2,"NATIVE")
            need(o["wav_sha256"]==rb["wav_sha256"] and o["output_pcm_sha256"]==rb["pcm_sha256"] and o["run_id"]==rb["run_id"]==v["run_id"] and o["recipe_sha256"]==v["recipe_sha256"]==ex.seal(r),"ARTIFACT")
            need(r["arm"]==arm and r["route"]==ROUTE and r["map_sha256"]==o["protection_map_sha256"]==m["map_sha256"] and o["protected"]==o["footprint"]==[[0,n]] and o["editable"]==[] and o["common_scalar_invariant"] is True,"PROTECTION")
            need(o["output_peak"]<=-1 and o["matched_control_max_residual"]<=2e-7 and o["elapsed_seconds"]<=r["budget"]["max_seconds"]==120 and r["budget"]["candidates"]==1,"MEASURE")
            need(d[arm.lower()+"_receipt"]==rb["receipt_sha256"],"ABLATION_RECEIPT")
            slots.append(dict(slot=fam+"-"+arm,status="ACTUAL_PRIVATE_CANDIDATE",source_sha256=s["g_raw_sha256"],source_pcm_sha256=s["g_pcm_sha256"],pcm_sha256=o["output_pcm_sha256"],wav_sha256=o["wav_sha256"],clock=s["g_clock"],frames=n,protection_map=m["map_sha256"],protected=o["protected"],editable=[],footprint=o["footprint"],route=ROUTE,recipe_sha256=v["recipe_sha256"],receipt_sha256=rb["receipt_sha256"],receipt=v["terminal_receipt"],job=v["job"],readback_job=v["readback_job"],gain_db=o["gain_db"],input_peak=o["input_peak"],output_peak=o["output_peak"],input_lufs=o["input_lufs"],output_lufs=o["output_lufs"],matched_control_max_residual=o["matched_control_max_residual"],localized_blocks=o["localized_blocks_checked"],budget=r["budget"],cost_seconds=o["elapsed_seconds"],subjective=None,linguistic_correctness=None,comparison="SAME_G_TECHNICAL_ONLY"))
            events.append(dict(slot=fam+"-"+arm,route=ROUTE,source_sha256=s["g_raw_sha256"],implementation_sha256=code[arm]["sha256"],recipe_sha256=v["recipe_sha256"],receipt_sha256=rb["receipt_sha256"],version=v["version_head"],parameters=dict(arm=arm,gain_db=o["gain_db"],ceiling_db=r["ceiling_db"],map_sha256=m["map_sha256"],budget=r["budget"]),cost_seconds=o["elapsed_seconds"],result="RENDERED",negative=None,scope="DEV_UNREVIEWED"))
        need(d["diagnostic"]["scalar_equivalent"] and d["diagnostic"]["samples_over_unity"][1:]==[0,0],"ABLATION")
        v=grants[fam+"-R"]
        events.append(dict(slot=fam+"-R",route="C03_PAIRED_DIAGNOSTIC",source_sha256=s["g_raw_sha256"],implementation_sha256=code["C03"]["sha256"],recipe_sha256=v["recipe_sha256"],receipt_sha256=receipts["C03"]["sha256"],version=code["C03"]["version"],parameters=dict(existing_recipe_reused=True,new_candidate=False,map_sha256=m["map_sha256"]),cost_seconds=d["elapsed_seconds"],result="NO_CHANGE",negative="LEVEL_NORMALIZED_SCALAR_EQUIVALENCE; NO_ELIGIBLE_LOCAL_EDIT",scope="DEV_UNREVIEWED"))
        groups.append(dict(family=fam,h_comparison="UNCOMPARABLE",technical_complete=True,subjective=None,matched_level_method="C03_GAIN_NORMALIZED_NUMERICAL_ABLATION_NOT_LISTENING",diagnostic=d["diagnostic"],new_candidate=False,receipt=a["g_first_c03_optimization"]["receipt"]))
    need(len(slots)==20 and len(groups)==5 and len(events)==20,"FIXED_DENOMINATOR")
    preview=ex.preview(events)
    need(len(preview["events"])==20,"EVENT_COUNT")
    return dict(format="audio-kg-r48-d01-feedback/1",source=source,code=code,receipt_evidence=receipts,scope=SCOPE,slots=slots,groups=groups,feedback=preview["events"],feedback_status="SCOPED_ENGINEERING_REVIEWED_NOT_CANONICAL_ADOPTION",execution_authority=False,quality="NOT_ASSESSED",subjective_status="UNKNOWN_NOT_RUN",h_objective="UNFULFILLED")

def consume(delta):
    need(delta["format"]=="audio-kg-r48-d01-feedback/1" and delta["execution_authority"] is False and delta["quality"]=="NOT_ASSESSED" and delta["scope"]==SCOPE,"SCOPE")
    slots=delta["slots"];groups=delta["groups"];events=delta["feedback"]
    need([s["slot"] for s in slots]==[f"R48-DEV-{i:02}-{arm}" for i in range(1,6) for arm in "HGER"] and len(groups)==5,"FIXED_DENOMINATOR")
    need(all(s["subjective"] is None for s in slots) and all(g["technical_complete"] and g["h_comparison"]=="UNCOMPARABLE" and g["subjective"] is None for g in groups),"QUALITY_SCOPE")
    p=ex.preview([e["event"] for e in events])
    need(p["events"]==events and len(events)==20,"FEEDBACK_FINGERPRINT")
    return dict(fixed_slots=len(slots),actual_groups=len(groups),feedback_events=len(events),counts={k:sum(e["event"]["result"]==k for e in events) for k in ("RENDERED","HOLD","NO_CHANGE")},execution_authority=False,quality="NOT_ASSESSED")

def advice(root,unit,facts,route=None):
    root=Path(root).resolve();m,b,s=ex.load(root)
    d=json.loads(ex.read(root,DELTA));summary=consume(d)
    q=ex.query(m,b,s,unit,facts,route)
    mapping={"mix.headroom":[ROUTE,"C03_PAIRED_DIAGNOSTIC"],"source.admission":["SOURCE_ADMISSION_H"],"composition.protection":[ROUTE,"C03_PAIRED_DIAGNOSTIC"],"vocal.pitch.shift":["C03_PAIRED_DIAGNOSTIC"],"vocal.timing.edit":["C03_PAIRED_DIAGNOSTIC"],"vocal.dynamics":["C03_PAIRED_DIAGNOSTIC"]}
    q["actual_dev_feedback"]=[e for e in d["feedback"] if e["event"]["route"] in mapping.get(unit,[]) and (route is None or e["event"]["route"]==route)]
    q["dev_summary"]=summary
    q["actual_feedback_scope"]="HISTORICAL_DSP_EVIDENCE_ONLY_NO_CURRENT_GRANT"
    return q
