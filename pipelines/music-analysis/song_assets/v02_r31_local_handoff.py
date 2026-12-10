"""R3.1 bounded local handoff: immutable R2 files plus professional vocal extension.
Not a transport, reservation, semantic import or adoption interface.
"""
from v02_r3_vocal_sidecar import canonical,sha,need,parse,pin
from v02_r3_vocal_overlay import compile_overlay,condition,PARENT_FILES,pins
FORMAT="audio-kg-r31-local-handoff/1"
EXT="13_VOCAL_EVIDENCE_EXTENSION.json"
PROMPT="14_VOCAL_EXTENSION_INSTRUCTIONS.txt"
def compose(parent_raw,files,sidecars,history,historical_raw,*,parent_sha256,batch_sha256):
    o=compile_overlay(parent_raw,files,sidecars,expected_parent_sha256=parent_sha256,expected_sidecar_batch_sha256=batch_sha256)
    need(canonical(o)==canonical(history["overlay"]),"prior overlay drift")
    h=history["historical_return_sha256"]
    need(pin(h) and sha(historical_raw)==h,"historical return pin")
    old=parse(historical_raw,524288)
    need(old["source_sha256"]==o["anchor"]["source_sha256"] and old["request_sha256"]!=o["anchor"]["parent_request_sha256"],"historical request isolation")
    by={x["anchor"]["clip_id"]:x for x in sidecars};rows={x["clip_id"]:x for x in history["rows"]}
    need(set(by)==set(rows),"history clip inventory")
    clips=[]
    for x in o["anchor"]["clips"]:
        k=x["clip_id"];s=by[k];r=rows[k]
        z=condition(s,history["historical_intervals"],kind="PROVIDER_LYRIC_INTERVAL_CANDIDATE",provenance_sha256=h)
        need(canonical(z)==canonical(r["conditioning"]),"condition drift")
        clips.append({"clip_id":k,"sidecar":s,"conditioning":z,"phoneme_state":"UNAVAILABLE_NO_PHONEME_SEQUENCE_OR_EMISSIONS"})
    payload={"format":"audio-kg-r31-vocal-extension/1","source_sha256":o["anchor"]["source_sha256"],"overlay":o,"clips":clips,"historical_return_sha256":h,"historical_lyric_intervals":history["historical_intervals"],"scope":"LOCAL_CANDIDATE_ONLY","dispatch_authorized":False,"acceptedClaims":0}
    extension={EXT:canonical(payload),PROMPT:("仅供控制器本地检查，不授权提交。原12_PROMPT.txt及10_RESPONSE_SCHEMA.json保持原样；未来另行授权后，按原约束单独生成整曲返回，并按本附包overlay及各sidecar的独立契约另行生成声乐扩展返回。不要把历史歌词候选当作新听辨或真实音素。原返回与扩展返回均不得自动导入。\n"+o["prompt"]+"\n读取 "+EXT+" 的 clips，遵守每项 sidecar.prompt；只使用该片段的 cards。").encode("utf-8")}
    need(len(extension[EXT])<=524288 and len(extension[PROMPT])<=8192,"extension budget")
    anchor={"format":FORMAT,"source_sha256":o["anchor"]["source_sha256"],"parent_candidate_sha256":parent_sha256,"parent_request_sha256":o["anchor"]["parent_request_sha256"],"overlay_request_sha256":o["request_sha256"],"base_files":pins(files),"extension_files":pins(extension),"dispatch_authorized":False,"canonical_import":False,"acceptedClaims":0}
    return {"anchor":anchor,"handoff_sha256":sha(canonical(anchor))},extension

def readback(manifest_raw,parent_raw,base_files,extension_files,*,expected_manifest_sha256):
    need(pin(expected_manifest_sha256) and sha(manifest_raw)==expected_manifest_sha256,"manifest pin")
    m=parse(manifest_raw,32768);a=m["anchor"]
    need(set(m)=={"anchor","handoff_sha256"} and a["format"]==FORMAT and m["handoff_sha256"]==sha(canonical(a)),"manifest identity")
    need(a["dispatch_authorized"] is False and a["canonical_import"] is False and type(a["acceptedClaims"])==int and a["acceptedClaims"]==0,"scope")
    need(sha(parent_raw)==a["parent_candidate_sha256"] and set(base_files)==PARENT_FILES and pins(base_files)==a["base_files"],"base file pin")
    need(set(extension_files)=={EXT,PROMPT} and pins(extension_files)==a["extension_files"],"extension file pin")
    need(len(extension_files[EXT])<=524288 and len(extension_files[PROMPT])<=8192,"extension budget")
    z=parse(extension_files[EXT],524288);o=z["overlay"];clips=z["clips"]
    need(z["source_sha256"]==a["source_sha256"] and o["request_sha256"]==a["overlay_request_sha256"],"extension source")
    sides=[x["sidecar"] for x in clips]
    replay=compile_overlay(parent_raw,base_files,sides,expected_parent_sha256=a["parent_candidate_sha256"],expected_sidecar_batch_sha256=o["anchor"]["sidecar_batch_sha256"])
    need(canonical(replay)==canonical(o) and o["anchor"]["parent_request_sha256"]==a["parent_request_sha256"],"extension replay")
    need([x["clip_id"] for x in clips]==[x["clip_id"] for x in o["anchor"]["clips"]],"clip order")
    counts={}
    for x in clips:
        need(x["clip_id"]==x["sidecar"]["anchor"]["clip_id"],"clip id")
        c=condition(x["sidecar"],z["historical_lyric_intervals"],kind="PROVIDER_LYRIC_INTERVAL_CANDIDATE",provenance_sha256=z["historical_return_sha256"])
        need(canonical(c)==canonical(x["conditioning"]),"condition mismatch")
        for v in c["rows"].values():counts[v["state"]]=counts.get(v["state"],0)+1
    return {"source_sha256":a["source_sha256"],"base_bytes":sum(map(len,base_files.values())),"extension_bytes":sum(map(len,extension_files.values())),"clips":len(clips),"cards":sum(len(x["cards"]) for x in sides),"conditioning":counts,"provider_effect":"NOT_RUN","musical_correctness":"NOT_ASSESSED","acceptedClaims":0}
