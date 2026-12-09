"""E02 composition of accepted D02/D03/D04 engineering candidates.

Only local candidate policy; original provider returns and terminal outcomes
are immutable. No automatic provider dispatch, semantic import or adoption.
"""
import copy,json
from v02_r2_knowledge_context import canonical,sha,require
from v02_r2_drive_exchange import bind_request,pins
from v02_r2_prompt_compiler import inventory_ids
from v02_r2_coverage_precision import compile_precision
from v02_r2_semantic_exchange import schema
from v02_r2_evidence_pack import acoustic_geometry

VERSION="audio-kg-r2-integrated-policy/1"
def pre_dispatch_route(pack,*,expected_index_sha256):
    """For a newly prepared song, explicitly no prior provider feedback.
    This is not an execution receipt or provider permission. The ordinary
    feedback route is evaluated only once a valid return exists.
    """
    i=pack["index"];require(sha(canonical(i))==expected_index_sha256 and i["files"]==pins(pack["files"]),"pre-dispatch pack pin")
    require(i["dispatch_authorized"] is False and i["acceptedClaims"]==0,"pre-dispatch scope")
    raw=pack["files"]["06_MEASURED_ACOUSTICS.json"];a=json.loads(raw)
    require(a["source_sha256"]==i["source_sha256"] and a["clock"]==i["clock"],"pre-dispatch source clock")
    p={"format":"audio-kg-r2-pre-dispatch-route/1","source_sha256":i["source_sha256"],"clock":i["clock"],"pcm_sha256":a["pcm_sha256"],
        "baseline_sha256":sha(raw),"state":"NO_CHANGE","reason":"NO_PRIOR_RETURN","route":None,"dispatch_authorized":False,"acceptedClaims":0}
    result={"plan_sha256":sha(canonical(p)),"state":"NO_CHANGE","reason":"NO_PRIOR_RETURN","acceptedClaims":0,"execution":"NOT_RUN"}
    return p,result

def compose(pack,catalog,diagnostic,route,route_result,*,expected_index_sha256,expected_diagnostic_sha256,expected_route_sha256,expected_route_result_sha256,task_id):
    require(sha(canonical(pack["index"]))==expected_index_sha256 and sha(canonical(diagnostic))==expected_diagnostic_sha256
        and sha(canonical(route))==expected_route_sha256 and sha(canonical(route_result))==expected_route_result_sha256,"exact composition pins")
    i=pack["index"];old=pack["files"];a=json.loads(old["06_MEASURED_ACOUSTICS.json"]);v=diagnostic["metrics"];clock=i["clock"]
    require(i["files"]==pins(old) and diagnostic["source_sha256"]==route["source_sha256"]==i["source_sha256"]
        and diagnostic["pcm_sha256"]==route["pcm_sha256"]==a["pcm_sha256"]
        and diagnostic["baseline_sha256"]==route["baseline_sha256"]==sha(old["06_MEASURED_ACOUSTICS.json"])
        and route_result["plan_sha256"]==expected_route_sha256 and route_result["state"]==route["state"]
        and route["clock"]==clock and diagnostic["acceptedClaims"]==route["acceptedClaims"]==route_result["acceptedClaims"]==0,"source/receipt binding")
    require(diagnostic["format"]=="audio-kg-r2-acoustic-run-diagnostic/1"
        and diagnostic["production_adoption"]=="NOT_AUTHORIZED" and route["dispatch_authorized"] is False
        and v["interpretation"]=="DECODED_PCM_THRESHOLD_RUNS_NOT_PROOF_OF_CLIPPING","diagnostic scope")
    require(v["frame_count"]==clock["frame_count"] and v["sample_rate_hz"]==clock["sample_rate_hz"] and v["channels"]==clock["source_channels"],"diagnostic geometry")
    require(v["samples_at_or_above_full_scale"]==a["samples_at_or_above_full_scale"] and len(v["windows"])==len(a["one_second_windows"]),"original global counts")
    ch=clock["source_channels"]
    sums=[0]*ch
    for x,y in zip(a["one_second_windows"],v["windows"]):
        require((x["start_frame"],x["end_frame"])==(y["start_frame"],y["end_frame"]),"window binding")
        c=y["per_channel_samples_at_or_above_full_scale"]
        require(len(c)==ch and all(type(k) is int and 0<=k<=x["end_frame"]-x["start_frame"] for k in c),"window count")
        sums=[k+l for k,l in zip(sums,c)]
        x["per_channel_samples_at_or_above_full_scale"]=c
    require(sums==v["per_channel_samples"] and sum(sums)==a["samples_at_or_above_full_scale"],"window sum")
    for key in ("per_channel_run_count","per_channel_max_consecutive","per_channel_runs_ge3"):
        require(len(v[key])==ch and all(type(x) is int and x>=0 for x in v[key]),"run metrics")
    require(all(0<=l<=r<=n and 0<=m<=n for l,r,m,n in zip(v["per_channel_runs_ge3"],v["per_channel_run_count"],v["per_channel_max_consecutive"],sums)),"run bounds")
    a["last_partial_window"]=a["one_second_windows"][-1] if clock["frame_count"]%clock["sample_rate_hz"] else None
    a["full_scale_run_diagnostics"]={k:v[k] for k in ("threshold_abs","per_channel_samples","per_channel_run_count","per_channel_max_consecutive","per_channel_runs_ge3","interpretation")}
    a["full_scale_run_diagnostics"]["measurement_sha256"]=expected_diagnostic_sha256
    ac=canonical(a);geom=acoustic_geometry(a,clock);require(geom==i["acoustic_geometry"],"geometry changed")
    if route["state"]=="LOCAL_CANDIDATE":
        require(route_result["candidate_only"]==[] and route_result["baseline_only"]==[],"distinct route needs separate decision")
        adaptive="NO_CHANGE_NO_DISTINCT_BOUNDARY"
    else:
        require(route["state"]=="NO_CHANGE","unknown route")
        if route["reason"]=="NO_PRIOR_RETURN":
            require(route["format"]=="audio-kg-r2-pre-dispatch-route/1" and route_result["execution"]=="NOT_RUN","pre-dispatch route scope")
            adaptive="NO_CHANGE_NO_PRIOR_RETURN"
        else:adaptive="NO_CHANGE_NO_QUALIFIED_REQUEST"
    receipt={"format":"audio-kg-r2-composed-acoustics-receipt/1","source_sha256":i["source_sha256"],"original_acoustics_sha256":sha(old["06_MEASURED_ACOUSTICS.json"]),
        "original_receipt_sha256":i["acoustics_receipt_sha256"],"diagnostic_sha256":expected_diagnostic_sha256,"composed_acoustics_sha256":sha(ac),"acceptedClaims":0}
    kg=json.loads(old["07_KNOWLEDGE_CONTEXT.json"]);kg["supplement_pins"]={"acoustics_sha256":sha(ac),"acoustics_receipt_sha256":sha(canonical(receipt))}
    files=old|{"06_MEASURED_ACOUSTICS.json":ac,"07_KNOWLEDGE_CONTEXT.json":canonical(kg)}
    idx=copy.deepcopy(i);idx.update(files=pins(files),acoustics_receipt_sha256=sha(canonical(receipt)),
        e02_composition={"original_index_sha256":expected_index_sha256,"diagnostic_sha256":expected_diagnostic_sha256,
            "route_sha256":expected_route_sha256,"route_result_sha256":expected_route_result_sha256,"adaptive_default":adaptive})
    aug={"index":idx,"files":files,"private_alias":pack["private_alias"]}
    pin=sha(canonical(idx))
    _,c=compile_precision(aug,catalog,expected_index_sha256=pin,task_id=task_id)
    f=c["files"].copy();inv=json.loads(f["11_EVIDENCE_INVENTORY.json"])
    before=set(inventory_ids(inv));ref="ACOUSTICS:full_scale_run_diagnostics";require(ref not in before,"reference collision")
    inv["reference_groups"]["06_MEASURED_ACOUSTICS.json"]=sorted(inv["reference_groups"]["06_MEASURED_ACOUSTICS.json"]+[ref]);inv["reference_count"]+=1
    require(set(inventory_ids(inv))==before|{ref},"inventory drift")
    anchor=copy.deepcopy(c["request"]["anchor"]);anchor.update(compiler=VERSION,inventory_sha256=sha(canonical(inv)),adaptive_default=adaptive)
    req=sha(canonical(anchor));prompt=f["12_PROMPT.txt"].decode();require(prompt.count(c["request"]["request_sha256"])==1,"request echo")
    prompt=prompt.replace(c["request"]["request_sha256"],req)
    prompt+="\nE02诊断证据：ACOUSTICS:full_scale_run_diagnostics 是解码后逐声道绝对幅值>=1的连续段统计；逐秒窗含各声道计数。不可用任意连续帧阈值证明硬削波、母带意图或乐器失真原因。结构补充候选不作为默认重复计算；如后续存在有效反馈，按适用范围与独立验证决定。\n"
    f.update({"10_RESPONSE_SCHEMA.json":canonical(schema(task_id,idx["source_sha256"],req,clock)),"11_EVIDENCE_INVENTORY.json":canonical(inv),"12_PROMPT.txt":prompt.encode()})
    require(len(f["12_PROMPT.txt"])<=anchor["max_prompt_bytes"],"prompt budget")
    request={"format":"audio-kg-r2-compiled-request/1","anchor":anchor,"request_sha256":req,"files":pins(f),
        "response_schema_sha256":sha(f["10_RESPONSE_SCHEMA.json"]),"prompt_sha256":sha(f["12_PROMPT.txt"]),
        "dispatch_authorized":False,"acceptedClaims":0,"canonical_import":False}
    candidate,public=bind_request(aug,{"files":f,"request":request},expected_compiled_sha256=sha(canonical(request)),expected_index_sha256=pin)
    return candidate,public,receipt

def policy(rows):
    require([x["ordinal"] for x in rows]==[4,1,15,8,5] and all(x["fixture_pass"] and x["negative_pass"]>=3 for x in rows),"five exact replays required")
    require(sum(x["original_state"]=="SUCCESS" for x in rows)==2,"original denominator")
    require(sum(x["original_state"]=="FAILED_OR_BLOCKED" for x in rows)==3,"original failures")
    return {"format":VERSION,"state":"LOCAL_POLICY_CANDIDATE_PENDING_ACCEPTANCE","fixed_denominator":20,"canary":5,"original_strict_success":2,"original_quarantined":3,
        "decisions":{"D02":"LIMITED_MEASURED_DIAGNOSTIC","D03":"LIMITED_EXACT_ENDPOINT_CONTRACT","D04":"NO_CHANGE_DEFAULT"},
        "provider_compliance":"NOT_RUN","derived_import":False,"independent_accuracy":"NOT_ASSESSED","remaining_canary_attempts":0,
        "next_batch_admission":False,"acceptedClaims":0,"rows":rows}
