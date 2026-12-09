"""Actual retained batch compile; locally fabricated response tests, never Gemini."""
import argparse,collections,copy,hashlib,json,pathlib
from v02_r3_vocal_sidecar import *
BATCH="88346c0b63d58b0d7d31e4a2c3b47a7f808a02ceda15f09ba7698f58888bafc3"
def file_sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(work,out):
    d=work/"v02-r3-cpu-models-376-7546381358";w=work.parent.parent
    b=(d/"professional-evidence-fc457506.json").read_bytes();need(sha(b)==BATCH,"batch pin")
    items=parse(b,1048576)["items"];need(len(items)==20,"item count")
    parent=work/"v02-r2-vocal-pair-341-7543466270/result.json"
    need(file_sha(parent)=="dc29726e01ed068f1c1c41c61e8500e9103f9635e528606374b0e682ef5b0570","role receipt")
    prior=json.loads(parent.read_text())
    by={(q["clip"]["id"],"estimated_"+role):q["separation"][role+"_sha256"] for q in prior["rows"] for role in ("vocals","residual")}
    sources={x["source"]["source_sha256"] for x in items if x["source"]["role"]!="solo_dev"}
    restore=json.loads((w/"operator/storage-cleanup-20261209-192431/native-pcm-plan.json").read_text())["items"]
    witnesses={}
    for r in restore:
        h=r["source_sha256"]
        if h not in sources or h in witnesses:continue
        p=w/r["clock"];need(file_sha(p)==r["clock_sha256"],"clock receipt pin")
        j=json.loads(p.read_text());z=j["receipt"];c=z["timeline"]
        req=p.parents[4]/"requests"/f'{j["ordinal"]:02}.json'
        need(file_sha(req)==j["request_sha256"],"request pin")
        q=json.loads(req.read_text())["row"]
        need(j["status"]=="DONE" and z["source_sha256"]==q["source_sha256"]==h and file_sha(pathlib.Path(r["source"]))==h,"source pin")
        need(c["kind"]=="DECODED_SOURCE_FRAME" and c["interval_semantics"]=="HALF_OPEN" and c["sample_rate_hz"]==q["metadata"]["rate"],"clock kind/rate")
        witnesses[h]={"source_sha256":h,"native_rate":c["sample_rate_hz"],"source_frames":c["frame_count"],"clock_receipt_sha256":r["clock_sha256"],"request_sha256":j["request_sha256"]}
    need(set(witnesses)==sources,"missing clock witness")
    groups=collections.defaultdict(list)
    for x in items:
        s=x["source"];k=(s["source_sha256"],s["clip_id"])
        if s["role"]!="solo_dev":
            role=s["role"].removeprefix("estimated_")
            need(by[(s["clip_id"],s["role"])]==s["role_sha256"]==file_sha(parent.parent/(s["clip_id"]+"-"+role+".f32")),"role pin")
        groups[k].append(x)
    requests=[];count=bad=valid=feedback=0;by_kind=collections.Counter()
    for (source,clip),group in sorted(groups.items()):
        r=compile_clip(group,batch_sha256=BATCH,clock_witness=witnesses.get(source));need(r==compile_clip(group,batch_sha256=BATCH,clock_witness=witnesses.get(source)),"nondeterministic compile")
        requests.append(r);cards=list(r["cards"].items());count+=len(cards)
        for q in r["cards"].values():by_kind[q["kind"]]+=1
        # All scalar cards round-tripped in bounded fixture batches.
        for i in range(0,len(cards),256):
            claims=[{"ref":k,**{a:c[a] for a in ("value","role","support_centers")}} for k,c in cards[i:i+256]]
            z={"format":RESPONSE,"request_sha256":r["request_sha256"],"claims":claims,"feedback":[{"target":"pitch","refs":[claims[0]["ref"]],"proposal":"LOCAL_TEST_FIXTURE","test":"independent reference required"}],"abstentions":["No provider audio access"],"acceptedClaims":0}
            raw=canonical(z);q=inspect(raw,r,expected_request_sha256=r["request_sha256"],expected_response_sha256=sha(raw));valid+=q["checked_measurements"];feedback+=q["feedback_candidates"]
            for field,value in (("value",None),("role","WRONG_ROLE"),("support_centers",[-1,-1]),("ref","UNKNOWN_REF")):
                zz=copy.deepcopy(z);zz["claims"][0][field]=value;raw=canonical(zz)
                try:inspect(raw,r,expected_request_sha256=r["request_sha256"],expected_response_sha256=sha(raw))
                except ValueError:bad+=1
                else:raise AssertionError("invalid accepted")
        # Every request, including empty card inventory, has abstention route.
        z={"format":RESPONSE,"request_sha256":r["request_sha256"],"claims":[],"feedback":[],"abstentions":["No qualified semantic claim"],"acceptedClaims":0}
        raw=canonical(z);inspect(raw,r,expected_request_sha256=r["request_sha256"],expected_response_sha256=sha(raw))
    need(len(requests)==16 and valid==count,"batch conservation")
    report={"format":"audio-kg-r3-vocal-sidecar-batch/1","origin":"LOCAL_COMPILE_ONLY_NO_PROVIDER","requests":requests,"summary":{"items":20,"requests":len(requests),"paired_clips":4,"native_bound_requests":sum(x["anchor"]["native_support"] is not None for x in requests),"cards":count,"by_kind":dict(by_kind),"fixture_scalar_checks":valid,"fixture_rejections":bad,"fixture_feedback":feedback,"abstention_routes":len(requests),"source_witnesses":list(witnesses.values()),"dispatch_authorized":False}}
    raw=canonical(report)
    with out.open("xb") as f:f.write(raw)
    print("RESULT",sha(raw),len(raw),json.dumps(report["summary"]))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
