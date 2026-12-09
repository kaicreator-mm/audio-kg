"""Local integration of two exact E02 candidates and two historical E01 returns."""
import argparse,collections,copy,pathlib
from v02_r3_vocal_overlay import *
BATCH="3975c5176613cea594f2eaf2bb1d3fa94acce665ff89a48264ce788334e94a8e"
POLICY="c546166b1f73258a1e367841ebdfae7cc35022e67fb0058fec14762a7a2c9762"
RECEIPT="dbc233b8c820dc21bb28c45bb71dd77e34d5c3e825ce4703d39949b940371437"
TRANSPORT="5c3371b7e50dfc268323d37345699d9c2f918d2b55f40ce89aed7c464f905f98"
def read(p,h,limit=1048576):
    b=p.read_bytes();need(sha(b)==h,"retained pin");return parse(b,limit)
def run(work,out):
    d=work/"v02-r3-cpu-models-376-7546381358"
    e=work/"v02-r2-e02-integrated-340-7542206333-r2";c=work/"v02-r2-e08-canary-336-7540309980"
    batch=read(d/"vocal-sidecar-9f7e1589.json",BATCH)
    policy=read(e/"policy-candidate.json",POLICY);receipt=read(c/"return-receipt.json",RECEIPT);transport=read(c/"transport-local.json",TRANSPORT)
    result=[];rejected=0;echoes=0;counts=collections.Counter()
    for ordinal in (5,8):
        name=f"{ordinal:02}";row=next(x for x in policy["rows"] if x["ordinal"]==ordinal)
        p=e/name;raw=(p/"candidate-private.json").read_bytes();parent=parse(raw,65536);source=parent["source_sha256"]
        f={k:(p/"candidate"/k).read_bytes() for k in PARENT_FILES}
        sidecars=[s for s in batch["requests"] if s["anchor"]["source_sha256"]==source];need(len(sidecars)==2,"expected paired clips")
        o=compile_overlay(raw,f,sidecars,expected_parent_sha256=row["candidate_sha256"],expected_sidecar_batch_sha256=BATCH)
        need(o==compile_overlay(raw,f,sidecars,expected_parent_sha256=row["candidate_sha256"],expected_sidecar_batch_sha256=BATCH),"repeat")
        rr=next(x for x in receipt["rows"] if x["ordinal"]==ordinal);tt=next(x for x in transport["rows"] if x["ordinal"]==ordinal)
        need(rr["state"]=="SUCCESS" and rr["disposition"]=="CANDIDATE_ONLY" and tt["source_sha256"]==source and tt["candidate_sha256"]==row["old_candidate_sha256"],"historical admission")
        old=read(c/name/"private/GEMINI_RESULT.json",rr["response_sha256"])
        need(old["source_sha256"]==source and old["request_sha256"]==tt["request_sha256"] and old["request_sha256"]!=o["anchor"]["parent_request_sha256"] and old["quality"]["acceptedClaims"]==0,"historical response not new")
        need(old["access"]["audio"]=="FULL_AUDIO_ANALYZED" and old["status"]=="COMPLETE_CANDIDATE","historical coverage")
        clock=parent["anchor"]["clock"];rate=clock["sample_rate_hz"];n=clock["frame_count"]
        intervals=[]
        for i,x in enumerate(old["lyrics"]):
            a,b=x["interval_s"];lo,hi=round(a*rate),round(b*rate);need(0<=lo<hi<=n,"lyric interval bounds")
            intervals.append({"id":f"historical-lyric-{i}","start":lo,"end":hi})
        by={};rows=[];returns={}
        for s in sidecars:
            key=s["anchor"]["clip_id"];by[key]=s
            cond=condition(s,intervals,kind="PROVIDER_LYRIC_INTERVAL_CANDIDATE",provenance_sha256=rr["response_sha256"])
            states=collections.Counter(x["state"] for x in cond["rows"].values());counts.update(states)
            stats={}
            for role in ("estimated_vocals","estimated_residual"):
                cards=[(k,v) for k,v in s["cards"].items() if v["role"]==role]
                pitch=[v for k,v in cards if v["metric"]=="median_pitch_hz"]
                voiced=sum((v["support_centers"][1]-v["support_centers"][0])//256+1 for v in pitch)
                stats[role]={"cards":len(cards),"voiced_candidate_frames":voiced,"pitch_regions":len(pitch),"conditioning":dict(collections.Counter(cond["rows"][k]["state"] for k,v in cards))}
            rows.append({"clip_id":key,"states":dict(states),"role_stats":stats,"conditioning":cond,"phoneme_state":"UNAVAILABLE_NO_PHONEME_SEQUENCE_OR_EMISSIONS"})
            claims=[{"ref":k,**{a:v[a] for a in ("role","value","support_centers")}} for k,v in sorted(s["cards"].items())[:256]]
            returns[key]={"format":"audio-kg-r3-vocal-sidecar-return/1","request_sha256":s["request_sha256"],"claims":claims,"feedback":[],"abstentions":["LOCAL_FIXTURE_ONLY"],"acceptedClaims":0}
        z={"format":RESPONSE,"request_sha256":o["request_sha256"],"returns":returns,"acceptedClaims":0}
        def validate(x):
            b=canonical(x);return inspect_extension(b,o,by,expected_overlay_sha256=o["request_sha256"],expected_response_sha256=sha(b))
        report=validate(z);echoes+=sum(x["checked_measurements"] for x in report["clip_inspections"].values())
        keys=list(returns)
        for kind in ("wrong_request","missing_clip","cross_clip","wrong_value"):
            zz=copy.deepcopy(z)
            if kind=="wrong_request":zz["request_sha256"]="f"*64
            elif kind=="missing_clip":del zz["returns"][keys[0]]
            elif kind=="cross_clip":zz["returns"][keys[0]]=copy.deepcopy(returns[keys[1]])
            else:zz["returns"][keys[0]]["claims"][0]["value"]=None
            try:validate(zz)
            except ValueError:rejected+=1
            else:raise AssertionError("negative accepted")
        result.append({"ordinal":ordinal,"overlay":o,"parent_locator":str(p.relative_to(work)),"sidecar_batch_locator":str((d/"vocal-sidecar-9f7e1589.json").relative_to(work)),"historical_return_sha256":rr["response_sha256"],"historical_interval_count":len(intervals),"historical_intervals":intervals,"rows":rows,"local_fixture_inspection":report})
    report={"format":"audio-kg-r3-vocal-overlay-batch/1","scope":"LOCAL_ONLY_NO_PROVIDER","items":result,"summary":{"songs":2,"clips":4,"parent_files_verified":18,"historical_lyric_intervals":sum(x["historical_interval_count"] for x in result),"states":dict(counts),"fixture_echoes":echoes,"fixture_rejections":rejected,"phoneme_intervals":0,"hsmm_runs":0,"dispatch_authorized":False}}
    b=canonical(report)
    with out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),canonical(report["summary"]).decode())
    print("ROLES",canonical([{"ordinal":x["ordinal"],"rows":[{k:v for k,v in q.items() if k!="conditioning"} for q in x["rows"]]} for x in result]).decode())
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
