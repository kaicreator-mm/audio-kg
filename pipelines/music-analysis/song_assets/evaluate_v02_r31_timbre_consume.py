"""Real retained receipt consumption; no audio or model execution."""
import argparse,pathlib,time,resource,shutil
from evaluate_v02_r31_new_source_pilot import scan
from v02_r31_compact_vocal import compile,readback,canonical,sha,need,parse
from v02_r31_timbre_consume import extend
from v02_r3_vocal_overlay import compile_overlay,inspect_extension,RESPONSE
from v02_r3_vocal_sidecar import RESPONSE as CHILD
PIN="aff3602ad7414388f0a48761f5ee13b5885aa94450ec31dff86ba3e09c5d2b74"
def run(w,out):
    start=time.process_time();_,inputs=scan(w);d=w/"v02-r3-cpu-models-376-7546381358"
    raw=(d/"r31-timbre-complement-2f908e34.json").read_bytes();need(sha(raw)==PIN,"actual receipt");q=parse(raw,1048576)
    need(q["acceptedClaims"]==0 and q["provider_calls"]==0 and q["production_adoption"] is False and q["gpu"] is False and q["scratch_released"],"scope")
    r=(d/"r31-compact-vocal-85c0d0cc/result.json").read_bytes();need(sha(r)=="9b3f9832b1d63468d151b138d86002ec190db7636a0f3bd8c5e190981847a31a","compact receipt")
    ix={x["ordinal"]:x for x in parse(r,524288)["rows"]};rows=[];outputs={};neg=0
    for i in (4,13):
        parent,files,demand,_=inputs[i];need("timbre" in demand["gaps"],"real demand")
        x=ix[i];b=(d/f"r31-compact-vocal-85c0d0cc/{i:02}-compact.json").read_bytes();ph=demand["parent_sha256"]
        sides,conds=readback(b,parent,files,expected_sha=x["sha256"],parent_sha=ph,original_sha=x["original_sha256"])
        need(all(c is None for c in conds),"no historical conditioning")
        items={v["clip"]["id"]:v for v in q["items"] if v["ordinal"]==i};need(set(items)=={s["anchor"]["clip_id"] for s in sides},"clip scope")
        bh=sha(canonical([PIN,x["sha256"],ph,"UNKNOWN_HARMONIC_GROUPS_ONLY_SCALAR_GRID_V1"]))
        ss=[];counts={}
        for s in sides:
            k=s["anchor"]["clip_id"];t,c=extend(s,items[k],PIN,bh);need(all(t["cards"][r]==v for r,v in s["cards"].items()),"old cards");ss.append(t);counts[k]=c
        o=compile_overlay(parent,files,ss,expected_parent_sha256=ph,expected_sidecar_batch_sha256=bh)
        qq=compile(parent,files,o,ss,conds,parent_sha=ph,original_sha=PIN);rb=canonical(qq);hh=sha(rb);need(len(rb)<=262144,"bounded compact")
        us,uc=readback(rb,parent,files,expected_sha=hh,parent_sha=ph,original_sha=PIN);need(canonical(us)==canonical(ss),"roundtrip")
        by={s["anchor"]["clip_id"]:s for s in us};echo=0
        for off in range(0,max(len(s["cards"]) for s in us),256):
            returns={}
            for k,s in by.items():
                claims=[{"ref":r,"value":v["value"],"role":v["role"],"support_centers":v["support_centers"]} for r,v in sorted(s["cards"].items())[off:off+256]]
                returns[k]={"format":CHILD,"request_sha256":s["request_sha256"],"claims":claims,"feedback":[],"abstentions":[],"acceptedClaims":0}
            rr=canonical({"format":RESPONSE,"request_sha256":o["request_sha256"],"returns":returns,"acceptedClaims":0})
            z=inspect_extension(rr,o,by,expected_overlay_sha256=o["request_sha256"],expected_response_sha256=sha(rr));echo+=sum(x["checked_measurements"] for x in z["clip_inspections"].values())
        old=sum(len(s["cards"]) for s in sides);total=sum(len(s["cards"]) for s in ss);need(echo==total,"echo")
        for bad,expected in ((rb+b"x",hh),(rb,"f"*64)):
            try:readback(bad,parent,files,expected_sha=expected,parent_sha=ph,original_sha=PIN)
            except ValueError:neg+=1
            else:raise AssertionError("negative accepted")
        full=qq|{"clips":[{"sidecar":v,"conditioning":None} for v in ss]}
        rows.append(dict(ordinal=i,old_cards=old,new_cards=total-old,total_cards=total,old_compact_bytes=len(b),new_compact_bytes=len(rb),full_bytes=len(canonical(full)),sha256=hh,local_echoes=echo,counts=counts,source_sha256=demand["source_sha256"]))
        outputs[i]=rb
    need(sum(x["new_cards"] for x in rows)==2688,"fixed selected scalar inventory")
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i,b in outputs.items():
            p=out/f"{i:02}-compact.json";p.write_bytes(b);need(p.read_bytes()==b,"readback")
        z=dict(format="audio-kg-r31-timbre-consume-result/1",scope="LOCAL_ACTUAL_RETAINED_EVIDENCE_CONSUMPTION",rows=rows,negative_rejections=neg,cpu_seconds=time.process_time()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,new_audio_runs=0,provider_calls=0,production_adoption=False)
        b=canonical(z);(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
