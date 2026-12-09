"""Actual local request compilation, historical replay on original request, fixtures only."""
import argparse,pathlib,copy,resource,time,shutil
from v02_r31_combined_candidate import *
from v02_r2_semantic_exchange import FORMAT as R2,MODULES
from r03q_combined import DIMENSIONS
from v02_r3_vocal_overlay import PARENT_FILES
from v02_r31_compact_vocal import unpack_clip
COMPACT="9b3f9832b1d63468d151b138d86002ec190db7636a0f3bd8c5e190981847a31a"
HISTORY={5:("84e69fffad233e1bda2d862b412b6d8205072421b89bf0e94ef5abfad4c7a456","4b6117268966a112e3f2c366e0cd0788bb31be31f0708f995445694d00f2bd83"),8:("b507505e77e31da5acf6b0f9cad9ad636635e1bb3c6b9b3a640e54ab2dc9db71","cc25412338fe904c7bdf271ad507bb46a5ee631eb54334ecb63730a82dbf8ffe")}
def exact(p,h,limit=1048576):
    b=p.read_bytes();need(sha(b)==h,"input pin");return parse(b,limit)
def fixture(p,q,req,blocked):
    a=p["anchor"];o=q["overlay"];sides=[unpack_clip(c)[0] for c in q["clips"]];n=a["clock"]["sample_rate_hz"];clip=sides[0]["anchor"]["native_support"]
    w={"format":R2,"pilot_id":a["task_id"],"source_sha256":a["source_sha256"],"request_sha256":p["request_sha256"],"status":"BLOCKED_SOURCE_ACCESS" if blocked else "PARTIAL_CANDIDATE","access":{"audio":"NOT_ACCESSED" if blocked else "PARTIAL_AUDIO_ANALYZED","analyzed_intervals_s":[] if blocked else [[clip["native_start"]/n,clip["native_end_exclusive"]/n]],"files_read":[],"limitations":["LOCAL_TEST_FIXTURE_NOT_PROVIDER"]},"model_reported":None,"language":{"language":None,"confidence":"UNASSESSED","notes":"fixture"},"dimensions":{} if blocked else {k:{"status":"NOT_ASSESSED","summary":"","findings":[],"missing":["fixture only"]} for k in DIMENSIONS},"sections":[],"lyrics":[],"adaptation":[],"candidate_relations":[],"conflicts":[],"feedback":{k:{"status":"NOT_ASSESSED","items":[],"reason":"fixture only"} for k in MODULES},"quality":{"independent_accuracy":"NOT_ASSESSED","rights":"UNKNOWN","acceptedClaims":0,"limitations":["fixture only"]}}
    ret={};findings=[]
    for i,s in enumerate(sides):
        k=s["anchor"]["clip_id"];claims=[];feedback=[]
        if not blocked and i==0:
            ref,c=next(iter(s["cards"].items()));claims=[{"ref":ref,"value":c["value"],"role":c["role"],"support_centers":c["support_centers"]}]
            feedback=[{"target":"source_attribution","refs":[ref],"proposal":"fixture: check source support","test":"fixture: independent reference required"}]
            findings=[{"clip_id":k,"refs":[ref],"statement":"fixture candidate only","limitations":"not actual listening","alternative":"unresolved source"}]
        ret[k]={"format":CHILD,"request_sha256":s["request_sha256"],"claims":claims,"feedback":feedback,"abstentions":["fixture only"],"acceptedClaims":0}
    return {"format":RETURN,"request_sha256":req["request_sha256"],"whole_song":w,"vocal_extension":{"format":EXT,"request_sha256":o["request_sha256"],"returns":ret,"acceptedClaims":0},"professional_findings":findings,"acceptedClaims":0}
def run(w,out):
    d=w/"v02-r3-cpu-models-376-7546381358/r31-compact-vocal-85c0d0cc";r=exact(d/"result.json",COMPACT)
    e=w/"v02-r2-e02-integrated-340-7542206333-r2";rem=w/"v02-r2-e03-remainder-341-7542671847";hist=w/"v02-r2-e08-canary-336-7540309980"
    rows=[];history=[];payloads={};neg=0;start=time.process_time()
    for x in r["rows"]:
        i=x["ordinal"];name=f"{i:02}";raw=(d/f"{name}-compact.json").read_bytes();need(sha(raw)==x["sha256"],"compact input");q=parse(raw,524288)
        loc=e/name if (e/name/"candidate-private.json").exists() else rem/name
        parent=(loc/"candidate-private.json").read_bytes() if loc.parent==e else canonical(parse((loc/"private/manifest.json").read_bytes(),4194304)["candidate"])
        files={k:(loc/"candidate"/k).read_bytes() for k in PARENT_FILES};p=parse(parent,65536)
        req=compile_request(parent,files,raw,parent_sha=q["parent_sha256"],compact_sha=x["sha256"],original_sha=x["original_sha256"]);h=req["request_sha256"]
        def check(z):
            b=canonical(z);return inspect_combined(b,req,parent,files,raw,expected_request_sha=h,expected_response_sha=sha(b))
        blocked=fixture(p,q,req,True);partial=fixture(p,q,req,False)
        a=check(blocked);b=check(partial);need(a["professional_candidates"]==0 and b["professional_candidates"]==1,"fixture scope")
        for kind in ("request","blocked_claim","foreign_ref","coverage","parent"):
            y=copy.deepcopy(blocked if kind=="blocked_claim" else partial)
            if kind=="request":y["request_sha256"]="f"*64
            if kind=="blocked_claim":y["vocal_extension"]=partial["vocal_extension"]
            if kind=="foreign_ref":y["professional_findings"][0]["refs"]=["foreign"]
            if kind=="coverage":
                iv=y["whole_song"]["access"]["analyzed_intervals_s"][0];iv[1]=(iv[0]+iv[1])/2
            if kind=="parent":y["whole_song"]["request_sha256"]="f"*64
            try:check(y)
            except ValueError:neg+=1
            else:raise AssertionError("fixture mutation accepted")
        if i in HISTORY:
            mh,rh=HISTORY[i];original=exact(hist/name/"private/manifest.json",mh);op=original["candidate"]
            oldfiles={k:(hist/name/"candidate"/k).read_bytes() for k in PARENT_FILES};need(op["files"]==pins(oldfiles),"historical files")
            returned=(hist/name/"private/GEMINI_RESULT.json").read_bytes()
            report=parent_check(op,oldfiles,returned,rh)
            need(op["request_sha256"]!=p["request_sha256"],"historical distinct request")
            try:parent_check(p,files,returned,rh)
            except ValueError:neg+=1
            else:raise AssertionError("historical response rebound")
            history.append({"ordinal":i,"response_sha256":rh,"original_request_sha256":op["request_sha256"],"inspection":report,"scope":"ORIGINAL_REQUEST_ONLY"})
        rb=canonical(req);payloads[i]=rb;rows.append({"ordinal":i,"request_sha256":h,"request_file_sha256":sha(rb),"request_bytes":len(rb),"base_files":9,"compact_sha256":x["sha256"],"fixture_blocked":True,"fixture_partial":True})
    need(len(rows)==18 and len(history)==2,"cohort")
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i,b in payloads.items():
            p=out/f"{i:02}-request.json";p.write_bytes(b);need(p.read_bytes()==b,"request readback")
        result={"format":"audio-kg-r31-combined-local-result/1","scope":"LOCAL_REQUEST_AND_FIXTURES_ONLY","rows":rows,"historical_replays":history,"negative_rejections":neg,"fixture_count":36,"cpu_seconds":time.process_time()-start,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"provider_calls":0,"canonical_import":False}
        b=canonical(result);(out/"result.json").write_bytes(b)
    except BaseException:shutil.rmtree(out);raise
    print("RESULT",sha(b),len(b),canonical(result).decode(),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
