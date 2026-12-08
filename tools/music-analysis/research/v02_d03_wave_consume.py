"""Consume a completed, pinned D03 wave without changing any original SAP.
The caller supplies an exact current wave checkpoint and inherited local scope.
Only successful, fixed-cohort members can create supplemental evidence views.
"""
import json,pathlib,sys
import v02_durable_job as j
import k02_d03_evidence as k
P=pathlib.Path
COHORT="57606f1933f8a38384adce5c5f199547f0e1ad483c5944c57f52c39607546a2a"
def pin(p,h):
    j.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"exact checkpoint")
    return json.loads(p.read_bytes())
def sealed_root(w,n):
    if n==1:return w/"v02-r1-e08-sap-witness-315-6c6a69cf/job/sap-witness-01/1/outputs/delivery/published"
    if n in (2,3):return w/("v02-r1-e08-sap-batch-315-eede806c/job/sap-%02d/1/outputs/delivery/published"%n)
    return w/("v02-r1-e08-sap-suffix-315-ae0d7bed/job/sap-%02d/1/outputs/delivery/published"%n)
def consume(w,wave,checkpoint,output,expected_ordinals):
    j.need(wave.is_dir() and wave.resolve().is_relative_to(w.resolve()) and not wave.is_symlink(),"wave path")
    z=pin(wave/"result.private.json",checkpoint)
    j.need(z["acceptedClaims"]==0 and sorted(x["ordinal"] for x in z["rows"])==sorted(expected_ordinals)
         and len(set(expected_ordinals))==len(expected_ordinals),"wave membership")
    q=pin(w/"v02-r1-e08-sap-cumulative-244-a9ab9245.json",COHORT)
    j.need(q["valid_sap"]==18 and q["final_access"]==0 and set(expected_ordinals)<={v["ordinal"] for v in q["rows"]},"fixed cohort")
    j.need(not output.exists(),"fresh consumer directory");output.mkdir(mode=0o700)
    rows=[]
    for row in z["rows"]:
        n=row["ordinal"];key="d03-full-%02d"%n;p=wave/("job-%02d"%n);st=j.status(p,row["plan_sha256"])
        j.need(st["states"]=={key:row["state"]} and st["lease"]=="FREE","actual wave status")
        if row["state"]!="DONE":
            rows.append(dict(ordinal=n,state=row["state"]));continue
        s=next(v for v in q["rows"] if v["ordinal"]==n);root=sealed_root(w,n)
        seals=list(root.glob("*/*/seal.json"));j.need(len(seals)==1,"one original seal")
        f=seals[0];anchor=dict(source_sha256=f.parent.parent.name,build_id=s["build_id"],seal_sha256=s["seal_sha256"])
        j.need(f.parent.name==anchor["build_id"] and j.digest(f)==anchor["seal_sha256"],"seal drift")
        a=p/key/"1";th=row["terminal_sha256"];rh=row["result_sha256"]
        auth=lambda ss,b,h:(ss,b,h)==(anchor["source_sha256"],anchor["build_id"],anchor["seal_sha256"])
        aa=lambda a,t,v,o:a==anchor and t==th and v==rh and o["ordinal"]==n and o["format"]=="audio-kg-d03-full-cpu-result/1"
        kw=dict(authorize=auth,authorize_attempt=aa)
        v=k.view(root,anchor,a,th,rh,**kw)
        j.need(k.readback(root,anchor,a,th,rh,v,**kw)==v and v["acceptedClaims"]==0 and all(x=="NO_RETAINED_FINDING" for x in v["professional_states"].values()),"candidate-only readback")
        f=output/("whole-%02d.json"%n);j.atomic(f,v)
        o=v["dimensions"]["vocal"]["observations"]
        rows.append(dict(ordinal=n,state="DONE",view_sha256=v["view_sha256"],file_sha256=j.digest(f),terminal_sha256=th,result_sha256=rh,blocks=len(o),frames=sum(x["frames"] for x in o),valid_frames=sum(x["valid_frames"] for x in o),notes=sum(x["events"]["note"]["count"] for x in o),activity=sum(x["events"]["activity"]["count"] for x in o),unobserved_tail_frames=v["unobserved_source_frames"],readback=True,acceptedClaims=0))
    out=dict(format="audio-kg-d03-wave-k02-consumption/1",wave_checkpoint_sha256=checkpoint,cohort_sha256=COHORT,actual=sum(x["state"]=="DONE" for x in rows),rows=rows,acceptedClaims=0)
    p=output/"result.private.json";j.atomic(p,out)
    return dict(checkpoint_sha256=j.digest(p),**out)
if __name__=="__main__":
    w,wave,pin_,out,ordinals=sys.argv[1:]
    print("D03_WAVE_K02_RESULT "+json.dumps(consume(P(w),P(wave),pin_,P(out),[int(x) for x in ordinals.split(",")]),sort_keys=True),flush=True)
