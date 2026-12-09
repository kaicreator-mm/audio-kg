"""Local one-call candidate wrapper; no transport, reservation or permission."""
from v02_r3_vocal_sidecar import canonical,sha,need,parse,pin,RESPONSE as CHILD
from v02_r3_vocal_overlay import inspect_extension,RESPONSE as EXT,pins
from v02_r31_compact_vocal import readback
from v02_r2_semantic_exchange import inspect,schema
FORMAT="audio-kg-r31-combined-candidate/1"
RETURN="audio-kg-r31-combined-return/1"
def parent_check(parent,files,raw,expected):
    a=parent["anchor"];inv=parse(files["11_EVIDENCE_INVENTORY.json"],1048576)
    need(sha(files["11_EVIDENCE_INVENTORY.json"])==a["inventory_sha256"] and inv["source_sha256"]==a["source_sha256"],"inventory pin")
    groups=inv["reference_groups"]
    need(set(groups)=={"01_EVIDENCE.json","02_TIMELINE_COMPACT.json","06_MEASURED_ACOUSTICS.json"},"inventory groups")
    ids=[v for rr in groups.values() for v in rr]
    need(len(ids)==len(set(ids))==inv["reference_count"],"inventory count")
    need(parse(files["10_RESPONSE_SCHEMA.json"],65536)==schema(a["task_id"],a["source_sha256"],parent["request_sha256"],a["clock"]),"existing schema")
    q=inspect(raw,task_id=a["task_id"],source_sha=a["source_sha256"],request_sha=parent["request_sha256"],clock=a["clock"],evidence_ids=ids,expected_sha=expected,max_bytes=a["max_response_bytes"])
    z=parse(raw,a["max_response_bytes"])
    need(a["audio_availability"]!="UNAVAILABLE" or z["status"]=="BLOCKED_SOURCE_ACCESS","audio condition")
    if a["instrumental_state"]=="VERIFIED_INSTRUMENTAL" and z["status"]!="BLOCKED_SOURCE_ACCESS":
        need(not z["lyrics"] and all(z["dimensions"][k]["status"]=="NOT_APPLICABLE" for k in ("lyrics","lyric_melody")),"instrumental condition")
    return q
def compile_request(parent_raw,files,compact_raw,*,parent_sha,compact_sha,original_sha):
    sides,_=readback(compact_raw,parent_raw,files,expected_sha=compact_sha,parent_sha=parent_sha,original_sha=original_sha)
    p=parse(parent_raw,65536);q=parse(compact_raw,524288);o=q["overlay"]
    a={"format":FORMAT,"source_sha256":p["source_sha256"],"parent_sha256":parent_sha,"parent_request_sha256":p["request_sha256"],"compact_sha256":compact_sha,"original_sha256":original_sha,"overlay_request_sha256":o["request_sha256"],"files":pins(files),"max_return_bytes":p["anchor"]["max_response_bytes"]+524288+65536,"planned_calls":1,"dispatch_authorized":False,"acceptedClaims":0}
    h=sha(canonical(a))
    prompt=("本地候选任务，未经新授权不得提交。一次请求同时读取真实原音频、原9个整曲文件及15_VOCAL_COMPACT.json。原12_PROMPT.txt和10_RESPONSE_SCHEMA.json适用于whole_song子对象；原声乐overlay及sidecar规则适用于vocal_extension子对象。不要改写其请求ID。最终只输出一个JSON对象，含format="+RETURN+"、request_sha256="+h+"、whole_song、vocal_extension、professional_findings、acceptedClaims=0。professional_findings为数组，最多16项，每项仅含clip_id、refs（1至8个已在该clip的claims精确回显的原始ref）、statement、limitations、alternative（非空字符串）。这是片段专业解释候选，不是音素、身份、技巧或生理真值。仅当自报实际听辨覆盖整个引用片段才允许该片段解释；未知则弃权。反馈复用子对象原有feedback合同。若whole_song为BLOCKED_SOURCE_ACCESS，则声乐子对象所有claims/feedback为空，每个片段明确abstentions，professional_findings为空。不以历史返回冒充本次返回。原始音频访问和独立正确性仍需外部证据。")
    need(len(prompt.encode())<=8192,"instruction budget")
    return {"anchor":a,"request_sha256":h,"prompt":prompt}
def inspect_combined(raw,request,parent_raw,files,compact_raw,*,expected_request_sha,expected_response_sha):
    a=request["anchor"]
    need(sha(canonical(a))==expected_request_sha==request["request_sha256"] and sha(raw)==expected_response_sha,"combined pin")
    need(canonical(compile_request(parent_raw,files,compact_raw,parent_sha=a["parent_sha256"],compact_sha=a["compact_sha256"],original_sha=a["original_sha256"]))==canonical(request),"request replay")
    p=parse(parent_raw,65536);q=parse(compact_raw,524288);sides,_=readback(compact_raw,parent_raw,files,expected_sha=a["compact_sha256"],parent_sha=a["parent_sha256"],original_sha=a["original_sha256"]);by={s["anchor"]["clip_id"]:s for s in sides}
    z=parse(raw,a["max_return_bytes"]);need(set(z)=={"format","request_sha256","whole_song","vocal_extension","professional_findings","acceptedClaims"} and z["format"]==RETURN and z["request_sha256"]==expected_request_sha and type(z["acceptedClaims"]) is int and z["acceptedClaims"]==0,"combined response")
    b=canonical(z["whole_song"]);whole=parent_check(p,files,b,sha(b));o=q["overlay"];b=canonical(z["vocal_extension"])
    vocal=inspect_extension(b,o,by,expected_overlay_sha256=a["overlay_request_sha256"],expected_response_sha256=sha(b))
    findings=z["professional_findings"];need(isinstance(findings,list) and len(findings)<=16,"finding count")
    returns=z["vocal_extension"]["returns"]
    if z["whole_song"]["status"]=="BLOCKED_SOURCE_ACCESS":
        need(not findings and all(not x["claims"] and not x["feedback"] and x["abstentions"] for x in returns.values()),"blocked source")
    for f in findings:
        need(set(f)=={"clip_id","refs","statement","limitations","alternative"} and f["clip_id"] in by,"finding shape")
        k=f["clip_id"];refs=f["refs"]
        need(isinstance(refs,list) and 1<=len(refs)<=8 and len(set(refs))==len(refs) and set(refs)<={v["ref"] for v in returns[k]["claims"]},"finding refs")
        need(all(isinstance(f[t],str) and 0<len(f[t].strip())<=2048 for t in ("statement","limitations","alternative")),"finding text")
        n=by[k]["anchor"]["native_support"]
        need(any(lo<=n["native_start"] and n["native_end_exclusive"]<=hi for lo,hi in whole["declared_coverage_frames"]),"finding outside declared audio")
    return {"whole_song":whole,"vocal":vocal,"professional_candidates":len(findings),"scope":"CANDIDATE_ONLY","independent_accuracy":"NOT_ASSESSED","acceptedClaims":0,"canonical_import":False,"dispatch_authorized":False}
