"""Exact two-song retained-role execution and comparison against prior artifacts."""
import argparse,collections,hashlib,pathlib,resource,shutil,time
from v02_r31_role_consumer import *
from v02_r31_local_handoff import EXT,PROMPT,PARENT_FILES,parse
from evaluate_v02_r31_local_handoff import BATCH,OVERLAY,PARENTS,exact
from music_algorithms.vocal_swift_f0 import SwiftPitch
RECEIPT="dc29726e01ed068f1c1c41c61e8500e9103f9635e528606374b0e682ef5b0570"
EVIDENCE="88346c0b63d58b0d7d31e4a2c3b47a7f808a02ceda15f09ba7698f58888bafc3"
RESTORE="b2fd451214d59128f4c8fc0187e1e0f290f3fb71e274cab6faac26c091c23a6f"
def file_sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def witnesses(work,batch,sources=None):
    root=work.parent.parent
    rows=exact(root/"operator/storage-cleanup-20261209-192431/native-pcm-plan.json",RESTORE,4194304)["items"]
    expected={x["source_sha256"]:x for x in batch["summary"]["source_witnesses"] if sources is None or x["source_sha256"] in sources};out={}
    for r in rows:
        h=r["source_sha256"]
        if h not in expected or h in out:continue
        p=root/r["clock"];j=exact(p,expected[h]["clock_receipt_sha256"],65536);z=j["receipt"];c=z["timeline"]
        req=p.parents[4]/"requests"/f'{j["ordinal"]:02}.json';q=exact(req,expected[h]["request_sha256"],1048576)["row"]
        need(j["status"]=="DONE" and j["request_sha256"]==expected[h]["request_sha256"] and z["source_sha256"]==q["source_sha256"]==h==file_sha(pathlib.Path(r["source"])),"original source")
        need(c["kind"]=="DECODED_SOURCE_FRAME" and c["interval_semantics"]=="HALF_OPEN" and c["sample_rate_hz"]==q["metadata"]["rate"],"clock contract")
        w={"source_sha256":h,"native_rate":c["sample_rate_hz"],"source_frames":c["frame_count"],"clock_receipt_sha256":r["clock_sha256"],"request_sha256":j["request_sha256"]}
        need(w==expected[h],"clock witness");out[h]=w
    need(set(out)==set(expected),"source count")
    return out
def run(work,out,ordinals=(5,8)):
    d=work/"v02-r3-cpu-models-376-7546381358";old=work/"v02-r2-vocal-pair-341-7543466270"
    b=exact(d/"vocal-sidecar-9f7e1589.json",BATCH,1048576);h=exact(d/"vocal-overlay-17300d09.json",OVERLAY,1048576)
    prev=exact(d/"professional-evidence-fc457506.json",EVIDENCE,1048576)
    truth={(x["source"]["clip_id"],x["source"]["role"]):x for x in prev["items"] if x["source"]["role"]!="solo_dev"}
    oldcards={s["anchor"]["clip_id"]:s["cards"] for s in b["requests"] if s["anchor"]["native_support"] and "witness" in s["anchor"]["native_support"]}
    need(isinstance(ordinals,tuple) and 1<=len(ordinals)<=2 and len(set(ordinals))==len(ordinals) and set(ordinals)<={5,8},"pilot ordinals")
    sources={q["overlay"]["anchor"]["source_sha256"] for q in h["items"] if q["ordinal"] in ordinals}
    receipt=exact(old/"result.json",RECEIPT,1048576);ws=witnesses(work,b,sources)
    oldcards={k:v for k,v in oldcards.items() if int(k.split("-")[0]) in ordinals}
    start=time.process_time();m=SwiftPitch();groups=collections.defaultdict(list);items=[];match=0;recipe=None
    for row in receipt["rows"]:
        c=row["clip"];cid=c["id"]
        if c["source_sha256"] not in sources:continue
        raw={role:(old/(cid+"-"+role+".f32")).read_bytes() for role in ("vocals","residual")}
        v,method=extract_pair(row,raw,ws[c["source_sha256"]],RECEIPT,m)
        need(recipe is None or recipe==method,"recipe drift");recipe=method
        for x in v:
            k=(cid,x["source"]["role"]);need(k in truth,"prior support")
            match+=int(canonical(x)==canonical(truth[k]));items.append(x)
        groups[c["source_sha256"]].append(v)
    need(len(items)==4*len(ordinals) and len(groups)==len(ordinals),"actual inventory")
    batch={"format":"audio-kg-r31-retained-role-evidence/1","items":items,"recipe":recipe,"scope":"LOCAL_CANDIDATE_ONLY"}
    raw=canonical(batch);bh=sha(raw)
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        (out/"role-evidence.json").write_bytes(raw)
        results=[];card_equal=0;cards=0
        for q in h["items"]:
            i=q["ordinal"]
            if i not in ordinals:continue
            p=work/q["parent_locator"];parent=(p/"candidate-private.json").read_bytes()
            base={k:(p/"candidate"/k).read_bytes() for k in PARENT_FILES}
            hist=(work/"v02-r2-e08-canary-336-7540309980"/f"{i:02}"/"private/GEMINI_RESULT.json").read_bytes()
            src=q["overlay"]["anchor"]["source_sha256"]
            manifest,ext,sides,z=make_handoff(parent,base,groups[src],witness=ws[src],history=q,historical_raw=hist,parent_sha256=PARENTS[i],batch_sha256=bh)
            dest=out/f"{i:02}";dest.mkdir(mode=0o700)
            for k,v in ext.items():(dest/k).write_bytes(v)
            mb=canonical(manifest);(dest/"handoff.json").write_bytes(mb)
            rb=readback((dest/"handoff.json").read_bytes(),(p/"candidate-private.json").read_bytes(),{k:(p/"candidate"/k).read_bytes() for k in PARENT_FILES},{k:(dest/k).read_bytes() for k in (EXT,PROMPT)},expected_manifest_sha256=sha(mb))
            need(rb==z,"disk readback")
            for s in sides:
                c=s["cards"];oldc=oldcards[s["anchor"]["clip_id"]];cards+=len(c)
                card_equal+=sum(k in oldc and canonical(v)==canonical(oldc[k]) for k,v in c.items())
            results.append({"ordinal":i,"manifest_sha256":sha(mb),**rb})
        result={"format":"audio-kg-r31-role-consumer-result/1","scope":"ACTUAL_RETAINED_ROLE_PIPELINE_CANDIDATE","roles":len(items),"same_role_evidence":match,"prior_cards":sum(map(len,oldcards.values())),"new_cards":cards,"exact_same_cards":card_equal,"batch_sha256":bh,"batch_bytes":len(raw),"recipe":recipe,"items":results,"cpu_seconds":time.process_time()-start,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"new_audio_cache_bytes":0,"payload_bytes":sum(p.stat().st_size for p in out.rglob("*") if p.is_file()),"production_adoption":False}
        v=canonical(result);(out/"result.json").write_bytes(v);print("RESULT",sha(v),len(v),v.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
