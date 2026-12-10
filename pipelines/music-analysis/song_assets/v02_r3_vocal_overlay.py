"""R3 local overlay on immutable R2 whole-song requests; no transport grant."""
from fractions import Fraction
from v02_r3_vocal_sidecar import canonical,sha,need,pin,parse,inspect
FORMAT="audio-kg-r3-whole-song-vocal-overlay/1"
RESPONSE="audio-kg-r3-whole-song-vocal-extension-return/1"
PARENT_FILES={"01_EVIDENCE.json","02_TIMELINE_COMPACT.json","06_MEASURED_ACOUSTICS.json","07_KNOWLEDGE_CONTEXT.json","08_CAPABILITY_ROUTES.json","09_EVIDENCE_PACK_INDEX.json","10_RESPONSE_SCHEMA.json","11_EVIDENCE_INVENTORY.json","12_PROMPT.txt"}

def pins(files):
    return [{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(files.items())]

def native_support(card,sidecar):
    a=sidecar["anchor"]["native_support"];rate=a["native_rate"];start=a["native_start"]
    lo,hi=card["support_centers"]
    return Fraction(start)+Fraction(lo*rate,16000),Fraction(start)+Fraction(hi*rate,16000)

def condition(sidecar,intervals,*,kind,provenance_sha256):
    """Join measured supports with supplied half-open source intervals.
    No forced assignment for partial overlap or ambiguous full containment.
    This function does not recognize phonemes or determine label truth.
    """
    need(kind in ("PROVIDER_LYRIC_INTERVAL_CANDIDATE","EXPLICIT_PHONEME_INTERVAL_CANDIDATE") and pin(provenance_sha256),"conditioning provenance")
    native=sidecar["anchor"]["native_support"];need(native is not None,"native support absent")
    seen=set()
    for x in intervals:
        need(set(x)=={"id","start","end"} and isinstance(x["id"],str) and x["id"] not in seen and type(x["start"])==type(x["end"])==int and 0<=x["start"]<x["end"],"interval geometry")
        seen.add(x["id"])
    out={}
    for ref,c in sidecar["cards"].items():
        a,b=native_support(c,sidecar)
        full=[x["id"] for x in intervals if x["start"]<=a and b<x["end"]]
        overlap=[x["id"] for x in intervals if a<x["end"] and b>=x["start"]]
        state="CONTAINED" if len(full)==1 and len(overlap)==1 else "AMBIGUOUS" if len(overlap)>1 else "PARTIAL" if overlap else "NO_OVERLAP_UNKNOWN"
        out[ref]={"state":state,"interval_ids":overlap}
    return {"kind":kind,"provenance_sha256":provenance_sha256,"rows":out,"independent_truth":"NOT_ASSESSED"}

def compile_overlay(parent_raw,files,sidecars,*,expected_parent_sha256,expected_sidecar_batch_sha256):
    need(pin(expected_parent_sha256) and sha(parent_raw)==expected_parent_sha256 and pin(expected_sidecar_batch_sha256),"parent/sidecar batch pin")
    parent=parse(parent_raw,65536);a=parent["anchor"];clock=a["clock"];source=a["source_sha256"]
    need(parent["format"]=="audio-kg-r2-drive-exchange-candidate/1" and parent["acceptedClaims"]==0 and parent["dispatch_authorized"] is False and parent["canonical_import"] is False,"parent scope")
    need(parent["request_sha256"]==sha(canonical(a)) and parent["source_sha256"]==source and pin(source),"parent identity")
    need(set(files)==PARENT_FILES and parent["files"]==pins(files),"parent files")
    need(sha(files["09_EVIDENCE_PACK_INDEX.json"])==a["pack_index_sha256"] and sha(files["11_EVIDENCE_INVENTORY.json"])==a["inventory_sha256"],"parent inventory")
    idx=parse(files["09_EVIDENCE_PACK_INDEX.json"],65536)
    need(idx["source_sha256"]==source and idx["clock"]==clock and clock["kind"]=="DECODED_SOURCE_FRAME" and clock["interval_semantics"]=="HALF_OPEN","parent clock")
    need(1<=len(sidecars)<=16,"clip count")
    refs=set();clips=[];prior_end=0
    for s in sorted(sidecars,key=lambda x:x["anchor"]["native_support"]["native_start"]):
        z=s["anchor"];n=z["native_support"]
        need(z["source_sha256"]==source and z["dispatch_authorized"] is False and s["request_sha256"]==sha(canonical(z)) and z["inventory_sha256"]==sha(canonical(s["cards"])),"sidecar identity")
        need({v["role"] for v in z["roles"]}=={"estimated_vocals","estimated_residual"} and n["native_rate"]==clock["sample_rate_hz"] and n["witness"]["source_frames"]==clock["frame_count"],"clip native binding")
        lo,hi=n["native_start"],n["native_end_exclusive"]
        need(type(lo)==type(hi)==int and prior_end<=lo<hi<=clock["frame_count"],"clip overlap or range")
        prior_end=hi
        need(not refs.intersection(s["cards"]),"clip ref collision");refs.update(s["cards"])
        for card in s["cards"].values():
            x,y=native_support(card,s);need(lo<=x<=y<hi,"card native bounds")
        clips.append({"clip_id":z["clip_id"],"request_sha256":s["request_sha256"],"sidecar_sha256":sha(canonical(s)),"native_interval":[lo,hi],"cards":len(s["cards"])})
    need(len({x["clip_id"] for x in clips})==len(clips),"clip ID collision")
    anchor={"format":FORMAT,"parent_candidate_sha256":expected_parent_sha256,"parent_request_sha256":parent["request_sha256"],"source_sha256":source,"clock":clock,"sidecar_batch_sha256":expected_sidecar_batch_sha256,"clips":clips,"dispatch_authorized":False,"acceptedClaims":0}
    h=sha(canonical(anchor))
    prompt=("本地整曲分析扩展候选；保留原12_PROMPT及10_RESPONSE_SCHEMA的整曲返回契约，另行返回声乐扩展对象。扩展 request_sha256="+h+
      "。只对列出的片段及其证据字段分析，不将估计分轨当作人声真值。扩展对象含 format="+RESPONSE+
      "、request_sha256、returns（按 clip_id 对应各附包独立返回）、acceptedClaims=0。每个子返回遵守各自 sidecar prompt；不得跨片段引用，不将片段测量外推整曲。未获授权不得调用服务。")
    return {"anchor":anchor,"request_sha256":h,"prompt":prompt}

def inspect_extension(raw,overlay,sidecars,*,expected_overlay_sha256,expected_response_sha256):
    need(pin(expected_overlay_sha256) and overlay["request_sha256"]==expected_overlay_sha256==sha(canonical(overlay["anchor"])),"overlay pin")
    need(pin(expected_response_sha256) and sha(raw)==expected_response_sha256,"return pin")
    z=parse(raw,524288)
    need(set(z)=={"format","request_sha256","returns","acceptedClaims"} and z["format"]==RESPONSE and z["request_sha256"]==expected_overlay_sha256 and type(z["acceptedClaims"])==int and z["acceptedClaims"]==0,"extension contract")
    expected={x["clip_id"]:x for x in overlay["anchor"]["clips"]}
    need(isinstance(z["returns"],dict) and set(z["returns"])==set(expected) and set(sidecars)==set(expected),"clip return inventory")
    checks={}
    for k in expected:
        s=sidecars[k];need(sha(canonical(s))==expected[k]["sidecar_sha256"],"sidecar pin")
        b=canonical(z["returns"][k]);checks[k]=inspect(b,s,expected_request_sha256=expected[k]["request_sha256"],expected_response_sha256=sha(b))
    return {"clip_inspections":checks,"parent_response_inspection":"SEPARATE_EXISTING_R2_CONTRACT","acceptedClaims":0,"canonical_import":False}
