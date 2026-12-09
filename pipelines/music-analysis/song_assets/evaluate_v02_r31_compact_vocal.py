"""Actual 18 baseline packages, compact and verify via original validators."""
import argparse,pathlib,collections,resource,time,shutil
from evaluate_v02_r31_new_source_pilot import scan
from v02_r31_compact_vocal import *
from v02_r31_local_handoff import readback as old_readback,EXT,PROMPT
from v02_r3_vocal_overlay import inspect_extension,RESPONSE
from v02_r3_vocal_sidecar import RESPONSE as CHILD
GROUPS=[([1,4,7,9],"d4f85e18fd36a3d86c0246651d9fa06fbfb5a8fca8cb7b4861ceee4d664c3e90"),([10,11,12,13],"0969dcccc252f280468b2acfce3a1e4e7417e23586c3dbdcf2be037b76f117b3"),([14,15,16,17],"6b7b0993922ebe0e8819177d319215469ba8de152d38eee1f202c02b752e4405"),([18,19],"ed349d2edbdba4b630c24a5226e31a43a236ef1eef91e254149eeb45a1a2e7b2")]
def exact(p,h):
    b=p.read_bytes();need(sha(b)==h,"receipt pin");return parse(b,524288)
def run(w,out):
    _,inputs=scan(w);d=w/"v02-r3-cpu-models-376-7546381358"
    sources={}
    for loc,ordinals,h in [(d/"r31-new-source-b9eda339",[2,3],"4d0f000b78b067a2250715ccfe7a70e97f10c368d9d0d5d8fbdc2126ec4e2652")]+[(d/f"r31-fixed20-81ef5b65-g{g:02}",o,h) for g,(o,h) in enumerate(GROUPS,1)]:
        j=exact(loc/"result.json",h);need({x["ordinal"] for x in j["items"]}==set(ordinals),"group scope")
        for x in j["items"]:
            i=x["ordinal"];p=loc/f"{i:02}-candidate.json";q=exact(p,x["candidate_sha256"])
            need(q["acceptedClaims"]==0 and q["dispatch_authorized"] is False,"candidate scope")
            sources[i]=(q["overlay"],q["sidecars"],[None]*len(q["sidecars"]),x["candidate_sha256"])
    for i,h in [(5,"e33e3da6206ae179b54cd8356da169ff49d4c94c4d3bf4a008f9784fcf82728b"),(8,"69504255a74e9ebdd26a57856345403ab33069d420d0e2bcf8bdf7c3f2fc1bf4")]:
        loc=d/"r31-professional-consumer-e5d02d0e"/f"{i:02}";parent,files,z,_=inputs[i]
        ext={k:(loc/k).read_bytes() for k in (EXT,PROMPT)}
        old_readback((loc/"handoff.json").read_bytes(),parent,files,ext,expected_manifest_sha256=h)
        q=parse(ext[EXT],524288)
        sources[i]=(q["overlay"],[x["sidecar"] for x in q["clips"]],[x["conditioning"] for x in q["clips"]],sha(ext[EXT]))
    need(set(sources)==set(inputs),"cohort")
    start=time.process_time();rows=[];neg=0;payloads={};conditions=collections.Counter()
    for i,(o,s,c,h) in sorted(sources.items()):
        parent,files,z,_=inputs[i];ph=z["parent_sha256"]
        q=compile(parent,files,o,s,c,parent_sha=ph,original_sha=h);raw=canonical(q);hh=sha(raw)
        ss,cc=readback(raw,parent,files,expected_sha=hh,parent_sha=ph,original_sha=h)
        need(canonical(ss)==canonical(s) and canonical(cc)==canonical(c),"lossless")
        # Original exact return contract: chunk local echoes at <=256 per clip.
        by={v["anchor"]["clip_id"]:v for v in ss};echo=0
        for startrow in range(0,max(len(v["cards"]) for v in ss),256):
            ret={}
            for k,v in by.items():
                claims=[{"ref":r,"value":x["value"],"role":x["role"],"support_centers":x["support_centers"]} for r,x in sorted(v["cards"].items())[startrow:startrow+256]]
                ret[k]={"format":CHILD,"request_sha256":v["request_sha256"],"claims":claims,"feedback":[],"abstentions":[],"acceptedClaims":0}
            b=canonical({"format":RESPONSE,"request_sha256":o["request_sha256"],"returns":ret,"acceptedClaims":0})
            x=inspect_extension(b,o,by,expected_overlay_sha256=o["request_sha256"],expected_response_sha256=sha(b));echo+=sum(v["checked_measurements"] for v in x["clip_inspections"].values())
        n=sum(len(v["cards"]) for v in ss);need(echo==n,"echo coverage")
        for v,x in zip(ss,cc):
            conditions.update({"NO_ADMITTED_PROVIDER_RETURN":len(v["cards"])} if x is None else collections.Counter(a["state"] for a in x["rows"].values()))
        for altered,orig in [(raw+b"x",h),(raw,"f"*64)]:
            try:readback(altered,parent,files,expected_sha=hh,parent_sha=ph,original_sha=orig)
            except ValueError:neg+=1
            else:raise AssertionError("bad compact accepted")
        # Comparable full encoding with same overlay, metadata and instructions.
        full=q.copy();full["clips"]=[{"sidecar":v,"conditioning":x} for v,x in zip(s,c)]
        rows.append({"ordinal":i,"cards":n,"full_bytes":len(canonical(full)),"compact_bytes":len(raw),"sha256":hh,"original_sha256":h,"groups":sum(len(v["groups"]) for v in q["clips"]),"local_echoes":echo})
        payloads[i]=raw
    need(sum(x["cards"] for x in rows)==8808,"baseline inventory")
    # A foreign parent cannot consume a correctly hashed compact package.
    parent,files,z,_=inputs[2]
    try:readback(payloads[1],parent,files,expected_sha=sha(payloads[1]),parent_sha=z["parent_sha256"],original_sha=sources[1][3])
    except ValueError:neg+=1
    else:raise AssertionError("foreign parent accepted")
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i,b in payloads.items():
            p=out/f"{i:02}-compact.json";p.write_bytes(b);need(p.read_bytes()==b,"disk readback")
        z={"format":"audio-kg-r31-compact-vocal-result/1","scope":"LOCAL_LOSSLESS_CANDIDATE_CONSUMPTION","rows":rows,"conditioning":dict(conditions),"negative_rejections":neg,"cpu_seconds":time.process_time()-start,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"new_pcm_cache_bytes":0,"provider_calls":0,"production_adoption":False}
        b=canonical(z);(out/"result.json").write_bytes(b)
    except BaseException:shutil.rmtree(out);raise
    print("RESULT",sha(b),len(b),b.decode(),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
