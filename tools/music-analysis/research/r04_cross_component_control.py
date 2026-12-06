"""R04 read-only cross-component consumer for exact retained source outputs.

No normalization, publication, provider invocation, DSP or new source claims.
A component's scope stays independent; intersection is not full-song coverage.
"""
import hashlib,json,pathlib,time,sys,copy
import sap
import sap_v2_contract as c
import p03_consumer_handoff as h3
import p04_consumer_handoff as h4
import p05_r04_consumption_witness as h5
import pipeline_v2_retained_text as h6
from r01i_retained_readback import PINS
P=pathlib.Path; ROOT=P(__file__).resolve().parents[3]
D=ROOT/"docs/architecture/v020/sap-v2"
CONTRACT=ROOT/"docs/architecture/v020/song-assets"
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(name):
    raw=(D/name).read_bytes();return json.loads(raw),sha(raw)
def check_raw(row):
    raw=row["raw"].encode();c.need(sha(raw)==row["sha256"],"handoff pin")
    z=json.loads(raw);c.need(z["acceptedClaims"]==0 and z["status"]=="PARTIAL" and z["production_eligible"] is False,"handoff status")
    return z,raw
def join(source,clock,parts):
    c.clock_check(clock)
    c.need(set(parts)=={"P03","P04","P05","P06"},"component set")
    out={k:[] for k in c.ROLES}
    bounded=[]
    for key,v in parts.items():
        c.need(v["source_sha256"]==source and v["clock"]==clock,"cross-component source/clock")
        c.need(c.pin(v["evidence_sha256"]) and v["status"] in ("PARTIAL","FAILED","NOT_RUN"),"component state")
        interval=v["interval"]
        if interval is not None:
            c.bounds(*interval,clock)
            if v["status"]=="PARTIAL":bounded.append(interval)
        c.need(set(v["roles"])<=set(c.ROLES),"role identity")
        for role,status in v["roles"].items():
            c.need(status in ("PARTIAL","NOT_RUN","FAILED"),"unexpected role promotion")
            if status!="NOT_RUN":
                c.need(v["status"]!="NOT_RUN" and (v["status"]!="FAILED" or status=="FAILED"),"failed component role promotion")
                out[role].append(dict(component=key,state=status,interval=interval,evidence_sha256=v["evidence_sha256"]))
    common=[max(x[0] for x in bounded),min(x[1] for x in bounded)] if bounded else None
    if common and common[0]>=common[1]:common=None
    states={k:("PARTIAL" if any(z["state"]=="PARTIAL" for z in v) else "FAILED" if v else "NOT_RUN") for k,v in out.items()}
    return dict(source_sha256=source,clock=clock,common_bounded_interval=common,role_status=states,
        role_evidence=out,status="PARTIAL",production_dispatch=False,acceptedClaims=0)

def run(w):
    t=time.monotonic()
    old=w/"t05-execution-7408431366";d=w/"t05-redispatch-7413398464"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","admission pin")
    c.need(c.file_sha(w/"t05-live-candidate-7f8ca05.private.json")=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","source manifest pin")
    orig=json.loads((old/"authenticated-comment.json").read_bytes())
    c.need(orig["id"]==7408431366 and orig["login"]=="kaicreator-mm" and sha(orig["body"].encode())=="67e7b59cd11f3bca2789cf276ef67095a30f1e19f777f672b96df04c01a244a0","original authority")
    c.need((d/"authority.txt").read_text().startswith("owner redispatch #236/7413398464"),"redispatch authority")
    allowed={s["sha256"] for s in json.loads((w/"t05-live-candidate-7f8ca05.private.json").read_bytes())["sources"]}
    files=json.loads((old/"sources/manifest.json").read_bytes())["files"]
    c.need(len(files)==len(allowed)==2 and {f["sha256"] for f in files}==allowed,"source scope")
    for f in files:c.need(c.file_sha(sap.safe(old/"sources",f["file"]))==f["sha256"],"actual source bytes")
    a3,ah3=load("P03-CONSUMER-HANDOFF-RESULT.json");a4,ah4=load("P04-CONSUMER-HANDOFF-RESULT.json")
    n3,_=load("P03-NATIVE-ASSET-DELTA-RESULT.json");n4,_=load("P04-NATIVE-ASSET-DELTA-RESULT.json")
    replay,rh=h5.pinned(ROOT,"P05-CANDIDATE-RETAINED-REPLAY-RESULT.json")
    seals,sh=h5.pinned(ROOT,"P05-REAL-SOURCE-LOCAL-SAP-RESULT.json")
    c.need(a3["actual_exit"]==a4["actual_exit"]==0,"prior handoff exit")
    schema=json.loads((CONTRACT/"records.schema.json").read_bytes())
    parts={};metrics={};rejects=[]
    for row in a3["rows"]:
        z,raw=check_raw(row);s=z["source_sha256"];alias=row["alias"];c.need(s in allowed,"P03 source")
        align=next(x for x in n3["rows"] if x["alias"]==alias)
        bundle=(D/("P03-DELIVERY-"+alias[-2:]+".json")).read_bytes();pin=sha(bundle)
        binding=row["binding"].encode();bh=sha(binding)
        c.need(pin==z["delivery_sha256"] and bh==z["alignment_binding_sha256"],"P03 handoff lineage")
        fresh=h3.make(d/"arm",bundle,pin,align["raw"].encode(),align["sha256"],binding,bh,alias,
            authorize=lambda h,r:h==pin and r["source_sha256"]==s,
            authorize_receipts=lambda pins,req:pins==PINS and set(req["inputs"])=={"admitted-01","admitted-02"})
        c.need(fresh==raw,"P03 actual handoff drift")
        parts[s]={"P03":dict(source_sha256=s,clock=z["clock"],interval=[0,z["clock"]["frame_count"]],
            evidence_sha256=sha(raw),status="PARTIAL",roles={k:v["status"] for k,v in z["roles"].items()})}
        metrics[s]=dict(P03_roles=len(z["roles"]),P03_asr=z["selected_asr"])
    for row in a4["rows"]:
        z,raw=check_raw(row);s=z["source_sha256"];i=row["alias"];c.need(s in parts,"P04 source")
        prev=next(x for x in n4["rows"] if x["alias"]==i)
        f=w/prev["local_locator"];c.need(f.resolve().is_relative_to(w.resolve()) and not f.is_symlink(),"P04 local scope")
        bundle=(D/("P04-DELIVERY-%02d.json"%i)).read_bytes();event=(D/("P04-EVENT-DELIVERY-%02d.json"%i)).read_bytes()
        binding=row["binding"].encode();pin=sha(bundle)
        fresh,assets=h4.make(bundle,pin,f.with_name("acoustic-metadata.json").read_bytes(),prev["metadata_sha256"],f.read_bytes(),
            event,sha(event),binding,sha(binding),schema,authorize=lambda h,r:h==pin and r["source_sha256"]==s)
        c.need(fresh==raw,"P04 actual handoff drift")
        root=w/row["local_locator"];c.need(root.resolve().is_relative_to(w.resolve()),"P04 retained handoff scope")
        for art in z["artifacts"]:
            data=sap.safe(root,art["path"]).read_bytes()
            c.need(data==assets[art["path"]] and sha(data)==art["sha256"] and len(data)==art["bytes"],"P04 actual asset bytes")
        parts[s]["P04"]=dict(source_sha256=s,clock=z["clock"],interval=z["interval"],evidence_sha256=sha(raw),
            status="PARTIAL",roles={k:v["status"] for k,v in z["roles"].items()})
        metrics[s]["P04_artifacts"]=len(z["artifacts"]);metrics[s]["P04_bytes"]=sum(x["bytes"] for x in z["artifacts"])
    for seal in seals["rows"]:
        s=seal["source_sha256"];rr=next(x for x in replay["rows"] if x["source_sha256"]==s)
        z=h5.witness(w,seal,rr);root=w/seal["local_locator"]
        plan=sap.read_json(root/"evidence/build-plan.json")
        clock={k:plan["timeline"][k] for k in ("sample_rate_hz","frame_count","source_channels")}
        c.need(sha(sap.canonical(plan["input_pins"]["native_clock"]))==seal["native_clock_sha256"],"P05 native receipt")
        parts[s]["P05"]=dict(source_sha256=s,clock=clock,interval=z["interval_native_frames"],evidence_sha256=seal["seal_sha256"],
            status="PARTIAL",roles={k:v["status"] for k,v in z["role_status"].items()})
        metrics[s].update(P05_pitch_windows=z["pitch"]["valid_windows"],P05_timbre_windows=z["timbre"]["valid_windows"],
            P05_notes=z["notes"]["count"],P05_activity=z["activity"]["count"])
    U=d/"sap-successor-23804e2";B=d/"gemini-drive-dev-v1";Q=B/"sap-g01-g02-v1";A=B/"actual-return-v1"
    c.need(c.file_sha(Q/"manifest.json")=="1b53b4e22068a55f23000ebfd9f416bcb7cfde0a4ae5441bd728bdc559930df8","P06 original manifest")
    pins={"G01":"c4119a9fa323e5da7817615f9d51bd8d3771e9e7a75f78d3b39d48898b9e033e","G02":"efc6601916f7c3a56b0a8d3f07fa05203012b9f39b0c9d30d3fcd165f7a93325"}
    reports={"G01":"0b66e9d2cfd6a0c714114782cf88b1ce442e36d23b82f74a6ca39615b961fed9","G02":"37a1fb89af84ee94958ad971daef0ea0a1c5652e51ac73aff624be8486fad592"}
    for row in sap.read_json(Q/"manifest.json")["rows"]:
        name=row["song"];root=next(x for x in (U/"published").glob("*/*") if x.name==row["build"])
        s=sap.read_json(sap.safe(root,"evidence/evidence-brief.json"))["content_sha256"]
        c.need(s in parts,"P06 source mismatch")
        plan=sap.read_json(root/"evidence/build-plan.json")
        clock={k:plan["timeline"][k] for k in ("sample_rate_hz","frame_count","source_channels")}
        f=A/(name+".json");c.need(c.file_sha(f)==pins[name],"P06 response")
        def auth(raw):
            z=json.loads(raw)
            return (z["source_sha256"],z["seal_sha256"],z["task_sha256"],z["response_sha256"],z["scope"])==(s,row["seal"],row["task_sha256"],pins[name],"RETAINED_TEXT_ONLY")
        args=(root,row["seal"],Q/row["task"],row["task_sha256"],f,pins[name],CONTRACT)
        kw=dict(expected_source_sha=s,authorize=auth)
        raw,children=h6.import_retained(*args,**kw)
        c.need(sha(raw)==reports[name] and h6.readback(*args,raw,children,**kw)==raw,"P06 retained report")
        z=json.loads(raw);c.need(z["audio_access"]=="NOT_USED" and z["provider_attestation"]=="UNRESOLVED","P06 audio scope")
        parts[s]["P06"]=dict(source_sha256=s,clock=clock,interval=None,evidence_sha256=sha(raw),
            status="PARTIAL",roles={"review":z["review_status"],"adaptation":z["adaptation_status"]})
        metrics[s].update(P06_findings=z["findings"],P06_plans=z["plans"],P06_references=z["references"],P06_audio="NOT_USED")
    results=[]
    for i,s in enumerate(sorted(parts),1):
        v=parts[s];clock=v["P03"]["clock"];z=join(s,clock,v)
        c.need(z["common_bounded_interval"]==[0,8*clock["sample_rate_hz"]],"common interval")
        c.need(z["role_status"]["lyrics"]=="NOT_RUN" and z["role_status"]["review"]=="PARTIAL","semantic boundary")
        for label,mut in [("source_swap",lambda x:x["P05"].update(source_sha256="0"*64)),
                          ("clock_drift",lambda x:x["P04"].update(clock=dict(clock,frame_count=clock["frame_count"]+1))),
                          ("role_promotion",lambda x:x["P06"]["roles"].update(review="AVAILABLE")),
                          ("interval_overrun",lambda x:x["P05"].update(interval=[0,clock["frame_count"]+1]))]:
            bad=copy.deepcopy(v);mut(bad)
            try:join(s,clock,bad)
            except ValueError:rejects.append(label)
            else:raise AssertionError(label)
        # Injected failure is a negative control, not actual source failure.
        bad=copy.deepcopy(v);bad["P06"].update(status="FAILED",roles={"review":"FAILED","adaptation":"FAILED"})
        fail=join(s,clock,bad)
        c.need(fail["role_status"]["review"]=="FAILED" and all(fail["role_status"][k]==z["role_status"][k] for k in c.ROLES if k not in ("review","adaptation")),"sibling isolation")
        rejects.append("semantic_failure_isolated")
        results.append(dict(alias=i,clock=clock,common_bounded_interval=z["common_bounded_interval"],role_status=z["role_status"],
            components={k:dict(evidence_sha256=x["evidence_sha256"],interval=x["interval"],status=x["status"]) for k,x in v.items()},
            metrics=metrics[s],join_sha256=sha(c.canonical(z)),production_dispatch=False,acceptedClaims=0))
    c.need(len(results)==2 and len(rejects)==10,"cross-component coverage")
    print("R04_CROSS_COMPONENT_PASS",json.dumps(dict(rows=results,negative_controls=rejects,elapsed_seconds=time.monotonic()-t,
        source_receipts=dict(P03=ah3,P04=ah4,P05_replay=rh,P05_seals=sh),actual_dsp_calls=0,provider_calls=0,
        external_transfer=False,acceptedClaims=0),sort_keys=True,allow_nan=False),flush=True)
if __name__=="__main__":run(P(sys.argv[1]))
