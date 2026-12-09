"""D01 bounded bidirectional evolution controller, candidate-only.

Separate a demonstrated engineering interface defect from musical hypotheses.
The original compiler remains the baseline. The local challenger never sends
a provider request and never mutates a production route or original seal.
"""
import copy,json,re
from v02_r2_knowledge_context import canonical,sha,require
from v02_r2_prompt_compiler import compile_prompt,inventory_ids
from v02_r2_semantic_exchange import schema
from v02_r2_drive_exchange import bind_request,inspect_return
from v02_r2_feedback_cards import typed_cards,INTERFACES
from v02_r2_evidence_pack import acoustic_geometry

VERSION="audio-kg-r2-evolution-controller/1"
EXTRA=("channel_correlation","samples_at_or_above_full_scale","trailing_quiet","last_partial_window")
PILOT_RETURN="911fb9b602d2b6a8251323db7d2514609734015f4d993fefd39dc03fb39a4071"
# Explicit local triage policy, not a learned classifier. Only for this pinned
# actual Pilot return. Other returns require their own bounded preregistration.
POLICY={
 "FB_EA_01":"EVIDENCE_INTERFACE","FB_PF_01":"EVIDENCE_INTERFACE","FB_PF_02":"EVIDENCE_INTERFACE",
 "FB_ALG_01":"VOCAL_GATE","FB_ALG_02":"HARMONY_WINDOW",
 "FB_TR_02":"SHARED_CANDIDATE_ROUTE","FB_VP_02":"SHARED_VALIDATION",
 "FB_ALG_03":"DEFER_RHYTHM","FB_FR_01":"DEFER_STRUCTURE","FB_TR_01":"DEFER_STRUCTURE",
 "FB_FR_02":"DEFER_PEAK_DIAGNOSTIC","FB_FR_03":"DEFER_TUNING_AND_SPECTRUM",
 "FB_TR_03":"DEFER_SPECTRUM","FB_VP_01":"REFERENCE_REQUIRED","FB_LC_01":"GOVERNANCE_ONLY",
}
def propose_targets(target,catalog):
    require(isinstance(target,str),"feedback target")
    known=set(catalog["capabilities"])
    # Single exact interface or capability ID, or explicit catalog tokens.
    if target in known:return {"state":"EXACT_CANDIDATE","ids":[target]}
    if target in INTERFACES:return {"state":"EXACT_INTERFACE_CANDIDATE","ids":[target]}
    ids=sorted(set(re.findall(r"(?<![A-Za-z0-9-])R82-EVAL-[A-Z0-9-]+(?![A-Za-z0-9-])",target)))
    return {"state":"EXPLICIT_TOKENS_NEED_REVIEW" if set(ids)&known else "UNRESOLVED_TARGET",
            "ids":sorted(set(ids)&known),"unknown_ids":sorted(set(ids)-known)}

def preregister_pilot(*,candidate,inventory,raw,catalog,expected_response_sha256,expected_compiled_sha256,expected_pack_sha256):
    require(expected_response_sha256==PILOT_RETURN and sha(raw)==PILOT_RETURN,"pinned actual Pilot")
    require(candidate["compiled_sha256"]==expected_compiled_sha256 and candidate["pack_index_sha256"]==expected_pack_sha256,"baseline request pin")
    require(inspect_return(candidate,inventory,raw,expected_response_sha256=PILOT_RETURN)["disposition"]=="CANDIDATE_ONLY","return scope")
    a=candidate["anchor"]
    cards=typed_cards(raw=raw,source_sha=a["source_sha256"],task_id=a["task_id"],request_sha=candidate["request_sha256"],clock=a["clock"],
      evidence_ids=inventory_ids(inventory),response_sha256=PILOT_RETURN,max_bytes=a["max_response_bytes"],catalog=catalog)
    z=json.loads(raw)
    targets={x["id"]:x["target"] for g in z["feedback"].values() for x in g["items"]}
    require(set(targets)==set(POLICY)=={x["id"] for x in cards["cards"]},"feedback inventory")
    rows=[{"id":k,"decision":POLICY[k],"target":propose_targets(targets[k],catalog),"raw_target_sha256":sha(targets[k].encode()),"adoption":"NOT_AUTHORIZED"} for k in sorted(targets)]
    directions=[
      {"id":"EVIDENCE_INTERFACE","state":"READY_LOCAL_ENGINEERING","feedback":["FB_EA_01","FB_PF_01","FB_PF_02"],
       "hypothesis":"More precise legal evidence references and exact target vocabulary reduce interface ambiguity.",
       "success":"Preserve every baseline ID, resolve new IDs to pinned measured fields/windows, valid C04 bind and exact schema, unchanged baseline bytes.",
       "failure":"Any digest/reference/scope/budget failure","max_local_pairs":1,"provider_attempts":0},
      {"id":"VOCAL_GATE","state":"BLOCKED_INDEPENDENT_REFERENCE","feedback":["FB_ALG_01","FB_TR_02","FB_VP_02"],
       "hypothesis":"Energy ratio gate may reduce nonvocal F0 candidates without losing quiet vocals.",
       "success":"Preregister independent voicing recall/false alarm, pitch, thresholds and quiet-vocal counterexamples before run.",
       "failure":"No independent support or unacceptable recall loss","max_local_pairs":0,"provider_attempts":0},
      {"id":"HARMONY_WINDOW","state":"BLOCKED_INDEPENDENT_REFERENCE","feedback":["FB_ALG_02","FB_TR_02","FB_VP_02"],
       "hypothesis":"Beat-synchronous windows may improve selective chord correctness and calibrated abstention.",
       "success":"F01 independent reference: six assessed groups and 240 seconds; preserve abstentions, preregister calibration and error limits.",
       "failure":"Insufficient reference or worse selective correctness","max_local_pairs":0,"provider_attempts":0}]
    return {"format":"audio-kg-r2-evolution-plan/1","version":VERSION,"source_sha256":candidate["source_sha256"],"response_sha256":PILOT_RETURN,
        "baseline_candidate_sha256":sha(canonical(candidate)),"pack_sha256":expected_pack_sha256,"catalog_sha256":sha(canonical(catalog)),
        "feedback":rows,"directions":directions,"budget":{"local_engineering_pairs":1,"music_pairs":0,"new_provider_attempts":0,"gpu":False},
        "acceptedClaims":0,"dispatch_authorized":False,"production_adoption":"NOT_AUTHORIZED"}

def challenger(pack,catalog,*,expected_index_sha256,task_id,max_prompt_bytes=16384,max_response_bytes=131072):
    baseline=compile_prompt(pack,expected_index_sha256=expected_index_sha256,task_id=task_id,max_prompt_bytes=max_prompt_bytes,max_response_bytes=max_response_bytes)
    original=sha(canonical(baseline["request"]))
    a=copy.deepcopy(baseline["request"]["anchor"])
    f=baseline["files"].copy();inv=json.loads(f["11_EVIDENCE_INVENTORY.json"])
    old_ids=set(inventory_ids(inv));ac=json.loads(pack["files"]["06_MEASURED_ACOUSTICS.json"])
    clock=pack["index"]["clock"]
    acoustic_geometry(ac,clock)
    require(all(k in ac for k in EXTRA),"measured fields absent")
    refs={"ACOUSTICS:"+k:ac[k] for k in EXTRA}
    for i,v in enumerate(ac["one_second_windows"]):
        refs["ACOUSTICS:window:"+str(i)]=v
    require(not old_ids.intersection(refs),"new reference collision")
    inv["reference_groups"]["06_MEASURED_ACOUSTICS.json"]=sorted(inv["reference_groups"]["06_MEASURED_ACOUSTICS.json"]+list(refs))
    inv["reference_count"]=len(old_ids)+len(refs)
    inv["locator_rules"]["06_MEASURED_ACOUSTICS.json"]="ACOUSTICS: prefix plus exact top-level metric key; ACOUSTICS:window:N means zero-based one_second_windows[N], native interval in row"
    require(set(inventory_ids(inv))==old_ids|set(refs),"inventory preservation")
    known=sorted(catalog["capabilities"])
    require(all(isinstance(k,str) and re.fullmatch(r"R82-EVAL-[A-Z0-9-]+",k) for k in known),"capability vocabulary")
    a.update(compiler=VERSION+"-challenger",inventory_sha256=sha(canonical(inv)),feedback_target_catalog_sha256=sha(canonical(catalog)))
    request=sha(canonical(a))
    s=baseline["files"]["12_PROMPT.txt"].decode()
    require(s.count(baseline["request"]["request_sha256"])==1,"baseline request echo")
    s=s.replace(baseline["request"]["request_sha256"],request)
    s+="\nD01工程候选增量：intervals 中 MOTIF 仅为4拍机械网格参考，不能当作已验证音乐动机。\n"
    s+="声学引用：ACOUSTICS:channel_correlation、ACOUSTICS:samples_at_or_above_full_scale、ACOUSTICS:trailing_quiet、ACOUSTICS:last_partial_window；逐秒窗用 ACOUSTICS:window:N（N 从0起）；按行原生帧定位。满刻度样本计数不等于硬削波。\n"
    s+="feedback.items.target 优先只填写一个精确能力ID或接口ID，不要附加自然语言；解释放在issue/proposal。若无合适ID，填写 UNRESOLVED_TARGET，禁止编造能力。多工具建议可拆分，但不为凑数生成反馈。\n"
    s+="合法能力候选ID："+", ".join(known)+"。接口ID："+", ".join(sorted(INTERFACES))+"。\n"
    f.update({"10_RESPONSE_SCHEMA.json":canonical(schema(a["task_id"],a["source_sha256"],request,a["clock"])),
              "11_EVIDENCE_INVENTORY.json":canonical(inv),"12_PROMPT.txt":s.encode()})
    require(len(f["12_PROMPT.txt"])<=max_prompt_bytes,"challenger prompt budget")
    z={"format":"audio-kg-r2-compiled-request/1","anchor":a,"request_sha256":request,
       "files":[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(f.items())],
       "response_schema_sha256":sha(f["10_RESPONSE_SCHEMA.json"]),"prompt_sha256":sha(f["12_PROMPT.txt"]),
       "dispatch_authorized":False,"acceptedClaims":0,"canonical_import":False}
    require(sha(canonical(baseline["request"]))==original,"baseline mutation")
    return baseline,{"files":f,"request":z},refs

def local_pair(pack,catalog,plan,*,expected_plan_sha256,task_id):
    require(sha(canonical(plan))==expected_plan_sha256 and plan["format"]=="audio-kg-r2-evolution-plan/1","preregistration pin")
    require(plan["source_sha256"]==pack["index"]["source_sha256"] and plan["catalog_sha256"]==sha(canonical(catalog))
        and plan["pack_sha256"]==sha(canonical(pack["index"])),"paired source/catalog")
    require(plan["budget"]=={"local_engineering_pairs":1,"music_pairs":0,"new_provider_attempts":0,"gpu":False}
        and 1<=len(plan["directions"])<=3 and plan["directions"][0]["id"]=="EVIDENCE_INTERFACE","bounded plan")
    require(plan["dispatch_authorized"] is False and plan["production_adoption"]=="NOT_AUTHORIZED","plan scope")
    b,c,refs=challenger(pack,catalog,expected_index_sha256=plan["pack_sha256"],task_id=task_id)
    br,bfiles=bind_request(pack,b,expected_compiled_sha256=sha(canonical(b["request"])),expected_index_sha256=plan["pack_sha256"])
    cr,cfiles=bind_request(pack,c,expected_compiled_sha256=sha(canonical(c["request"])),expected_index_sha256=plan["pack_sha256"])
    require(br["request_sha256"]!=cr["request_sha256"] and not cr["dispatch_authorized"],"paired request isolation")
    return {"format":"audio-kg-r2-local-paired-result/1","plan_sha256":expected_plan_sha256,"baseline":sha(canonical(br)),"challenger":sha(canonical(cr)),
      "baseline_references":len(inventory_ids(json.loads(b["files"]["11_EVIDENCE_INVENTORY.json"]))),
      "challenger_references":len(inventory_ids(json.loads(c["files"]["11_EVIDENCE_INVENTORY.json"]))),"new_resolved_refs":len(refs),
      "baseline_bytes":sum(map(len,bfiles.values())),"challenger_bytes":sum(map(len,cfiles.values())),
      "engineering":"PASS_LOCAL_INTERFACE_ONLY","music_quality":"NOT_ASSESSED","provider_effect":"NOT_RUN",
      "decision":"NO_CHANGE_PRODUCTION","acceptedClaims":0,"dispatch_authorized":False}
