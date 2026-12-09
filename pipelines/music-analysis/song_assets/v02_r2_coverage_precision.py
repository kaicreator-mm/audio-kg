"""D03 exact endpoint contract. No padding, provider call or production adoption.

The v2 seconds schema is retained for old request hashes; the new compiler
binds an explicit endpoint contract to the request. Derived partial views
are separate provenance objects, never original provider returns.
"""
import copy,json
from v02_r2_knowledge_context import canonical,sha,require
from v02_r2_semantic_exchange import schema,clock_duration
from v02_r2_evolution_controller import challenger
from v02_r2_drive_exchange import bind_request,inspect_return
VERSION="audio-kg-r2-coverage-precision/1"

def endpoint(clock):
    n,r=clock["frame_count"],clock["sample_rate_hz"]
    sec=clock_duration(clock)
    require(round(sec*r)==n,"six-decimal endpoint not exact at native rate")
    return {"frame_count":n,"sample_rate_hz":r,"full_interval_s":[0,sec],
            "decimal_places":6,"half_open":True,"coverage":"SELF_REPORTED_ONLY"}

def compile_precision(pack,catalog,*,expected_index_sha256,task_id):
    _,b,_=challenger(pack,catalog,expected_index_sha256=expected_index_sha256,task_id=task_id)
    bp=sha(canonical(b["request"]));f=b["files"].copy();a=copy.deepcopy(b["request"]["anchor"])
    ep=endpoint(a["clock"]);a.update(compiler=VERSION,coverage_contract=ep)
    req=sha(canonical(a));s=f["12_PROMPT.txt"].decode()
    old=b["request"]["request_sha256"];require(s.count(old)==1,"request echo")
    s=s.replace(old,req)
    sec=f'{ep["full_interval_s"][1]:.6f}'
    s+="\nD03覆盖合同：仅实际完整听辨时，access.analyzed_intervals_s 必须直接复制 [[0,"+sec+"]]，终点对应原生 "+str(ep["frame_count"])+" 帧。不要截到毫秒、不要重新计算或四舍五入到更少位。\n"
    s+="若仅听辨部分，保持实际覆盖并填 PARTIAL_CANDIDATE / PARTIAL_AUDIO_ANALYZED；不可补齐未听辨的尾部或中间缺口。所有时间以半开区间和实际原生帧为准。全曲覆盖仅为模型自报。\n"
    f.update({"12_PROMPT.txt":s.encode(),"10_RESPONSE_SCHEMA.json":canonical(schema(a["task_id"],a["source_sha256"],req,a["clock"]))})
    require(len(f["12_PROMPT.txt"])<=a["max_prompt_bytes"],"prompt budget")
    z={"format":"audio-kg-r2-compiled-request/1","anchor":a,"request_sha256":req,
       "files":[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(f.items())],
       "response_schema_sha256":sha(f["10_RESPONSE_SCHEMA.json"]),"prompt_sha256":sha(f["12_PROMPT.txt"]),
       "dispatch_authorized":False,"acceptedClaims":0,"canonical_import":False}
    require(sha(canonical(b["request"]))==bp,"baseline mutated")
    return b,{"files":f,"request":z}

def derive_partial(candidate,inventory,raw,*,expected_raw_sha256,expected_candidate_sha256,terminal_raw,expected_terminal_sha256):
    require(sha(raw)==expected_raw_sha256 and sha(canonical(candidate))==expected_candidate_sha256
        and sha(terminal_raw)==expected_terminal_sha256,"original receipt pins")
    term=json.loads(terminal_raw)
    require(term["state"]=="FAILED_OR_BLOCKED" and term["response_sha256"]==expected_raw_sha256,"original terminal")
    try:inspect_return(candidate,inventory,raw,expected_response_sha256=expected_raw_sha256)
    except ValueError as ex:require(str(ex)=="declared full coverage gap","not isolated coverage defect")
    else:raise ValueError("original is not quarantined")
    z=json.loads(raw);ep=endpoint(candidate["anchor"]["clock"]);iv=z["access"]["analyzed_intervals_s"]
    require(z["access"]["audio"]=="FULL_AUDIO_ANALYZED" and len(iv)==1 and iv[0][0]==0,"not single tail gap")
    gap=ep["frame_count"]-round(iv[0][1]*ep["sample_rate_hz"])
    require(0<gap<=ep["sample_rate_hz"]/1000,"not sub-ms tail case")
    z["status"]="PARTIAL_CANDIDATE";z["access"]["audio"]="PARTIAL_AUDIO_ANALYZED"
    z["access"]["limitations"].append("LOCAL_DERIVED_PARTIAL_ONLY: original interval unchanged; no observation of missing tail inferred.")
    derived=canonical(z);report=inspect_return(candidate,inventory,derived,expected_response_sha256=sha(derived))
    require(report["disposition"]=="CANDIDATE_ONLY" and z["access"]["analyzed_intervals_s"]==iv,"derived partial validation")
    return {"format":"audio-kg-r2-derived-partial-diagnostic/1","origin":"LOCAL_DERIVED_NOT_PROVIDER_RETURN",
       "source_sha256":candidate["source_sha256"],"original_response_sha256":expected_raw_sha256,
       "original_terminal_sha256":expected_terminal_sha256,"original_candidate_sha256":expected_candidate_sha256,
       "derived_sha256":sha(derived),"missing_tail_frames":gap,"reported_intervals_s":iv,
       "inspection":report["inspection"],"import_authorized":False,"acceptedClaims":0},derived
