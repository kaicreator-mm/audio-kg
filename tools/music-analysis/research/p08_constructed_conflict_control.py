"""P08 actual constructed source/preseal and correlated alternative control.

Reuse R04 frozen synthetic source and actual algorithm functions. No real-song
quality promotion, provider call, external permission, or qualification arm
reuse. This is a new local integration control, not another R04 trial.
"""
import pathlib,json,sys,tempfile,time
import sap
import sap_v2_contract as c
import pipeline_v2_intent as intent
import pipeline_v2_prepare as prep
import pipeline_v2_encoded_audio as encoded
import pipeline_v2_normalize as n
import p08_staged_output as stage
import r04_two_child_control as r
from mix_event_delivery import NAMES
from source_clock import NativeClock
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3];CONTRACT=ROOT/"docs/architecture/v020/song-assets"
def run(root,head,consume=None):
    t=time.monotonic();path=root/"reference.wav";r.fixture(path);s=c.file_sha(path)
    c.need(s=="c6add76482ab08bb692d098fe0cc02fce613f8f942924c2c63d4b1296b5fed02","frozen synthetic source identity")
    source=intent.source_identity(path,s,"P08-constructed-control",{})
    authority=c.canonical(dict(scope="P08_LOCAL_SYNTHETIC_ONLY",source_sha256=s,provider_calls=0,acceptedClaims=0))
    budget=dict(cpu_seconds=60,gpu_seconds=0,storage_bytes=4*1024**2,provider_calls=0,provider_timeout_seconds=0)
    draft=intent.draft(source,"analysis",budget,separation=False,semantic=False)
    it=intent.freeze(draft,{k:"1"*64 for k in draft["stages"]},{k:"2"*64 for k in draft["stages"]},{"analysis":n.sha(authority)},lambda *a:True,lambda *a:True)
    ih=n.sha(it);prepared,samples=prep.prepare(path,source,authorize=lambda x:x==source)
    ph=n.sha(prepared);pobj=prep.verify_pcm(prepared,samples,ph,source);clock=pobj["clock"]
    verify_intent=lambda i,x,h:(i,x,h)==(ih,source,ph)
    audio,mapping,snapshot=encoded.make(prepared,samples,ph,source,ih,0,r.N,
        authorize_local=lambda x:x==source,verify_intent=verify_intent,max_bytes=1024**2)
    sh=n.sha(snapshot)
    snap=encoded.verify(audio,mapping,snapshot,sh,prepared,samples,ph,source,ih,
        authorize_local=lambda x:x==source,verify_intent=verify_intent,max_bytes=1024**2)
    # Snapshot is local and immutable before the two actual chord outputs.
    original_snapshot=bytes(snapshot);st=c.canonical(r.static(path,s));static=json.loads(st)
    # Match the actual R04 JSON worker boundary, not in-process tuples.
    su=c.canonical(r.supplement(static,s,n.sha(st)));supplement=json.loads(su)
    c.need(static["actual_route"]=="FIXED_CQT_CANDIDATE" and supplement["grid_scope"]=="CONSTRUCTED_ORACLE_ONLY","R04 route boundary")
    c.need(static["feature_sha256"]==supplement["feature_sha256"],"shared feature")
    schema=(CONTRACT/"records.schema.json").read_bytes();blobs={};approved={}
    def put(raw):
        h=n.sha(raw);blobs[h]=raw;return h
    plan=dict(format="audio-kg-p08-normalization-plan/2",source_sha256=s,clock=clock,schema_sha256=n.sha(schema),
        observations=[],selected={},alignment=None,preseal=None,numeric=[],historical_text=None,acceptedClaims=0)
    def add(id,role,receipt,payload,method,status="PARTIAL",group="shared-cqt",interval=None):
        row=dict(id=id,role=role,source_sha256=s,clock=clock,interval=interval,status=status,
            reason="Constructed source local control; not production",receipt_sha256=put(receipt),
            payload_sha256=put(payload) if payload is not None else None,method=method,correlation_group=group)
        approved[id]=c.canonical(row);plan["observations"].append(row);return row
    for key,role,k in (("source-clock","metadata","native"),("decoded-quality","production","quality")):
        row=add(key,role,prepared,c.canonical(pobj[k]),"P02",group="P02")
        c.need(row["payload_sha256"]==snap["evidence"][key]["sha256"],"actual supplied payload")
    def event_rows(z,method):
        rr=[]
        for i,(a,b,label) in enumerate(z["rows"]):
            rr.append(dict(record_type="event",id=method+"-"+str(i),track="mix",kind="chord",start_frame=a,end_frame=b,
                state="CANDIDATE" if label else "AMBIGUOUS",provenance_id=method,
                value=dict(label=NAMES[label[0]]+":"+label[1] if label else None,vocabulary="major-minor-triads",score=None,label_state="LABEL" if label else "AMBIGUOUS"),
                quality_flags=["NO_INDEPENDENT_REFERENCE"] if label else ["ABSTAINED"]))
        return b"".join(c.canonical(x)+b"\n" for x in rr)
    a=add("fixed","chords",st,event_rows(static,"fixed"),"R04-fixed",interval=[0,r.N])
    b=add("oracle","chords",su,event_rows(supplement,"oracle"),"R04-constructed-oracle",interval=[0,r.N])
    # Deliberate isolated provider failure fixture, not a real provider call.
    failed=c.canonical(dict(format="audio-kg-p08-injected-failure/1",source_sha256=s,scope="SYNTHETIC_NO_PROVIDER",status="FAILED",acceptedClaims=0))
    add("failed-lyrics","lyrics",failed,None,"injected-control",status="FAILED",group="fixture")
    plan["selected"]={"chords":["fixed"]}
    plan["preseal"]=dict(snapshot_sha256=put(snapshot),supplied={k:dict(observation_id=k,sha256=v["sha256"]) for k,v in snap["evidence"].items()},
        later={"fixed-chords":dict(observation_id="fixed",sha256=a["payload_sha256"]),"oracle-chords":dict(observation_id="oracle",sha256=b["payload_sha256"])})
    def verify(row,receipt,payload):
        role=row["role"]
        if role=="preseal_snapshot":
            return receipt==original_snapshot and payload is None and encoded.verify(audio,mapping,receipt,sh,prepared,samples,ph,source,ih,
                authorize_local=lambda x:x==source,verify_intent=verify_intent,max_bytes=1024**2)==snap
        if role=="preseal_locator":
            key=row["key"];origin=row["original"];obs=row["observation"]
            return key in snap["evidence"] and origin==snap["evidence"][key] and origin["provenance_sha256"]==ph and receipt==prepared and payload==c.canonical(pobj[origin["locator"][2:]]) and approved[obs["id"]]==c.canonical(obs)
        return approved.get(row["id"])==c.canonical(row) and n.sha(receipt)==row["receipt_sha256"] and (payload is None if row["payload_sha256"] is None else n.sha(payload)==row["payload_sha256"])
    raw=c.canonical(plan);anchor=n.sha(raw);kw=dict(read_blob=blobs.get,authorize=lambda x:x==raw,verify_receipt=verify)
    report,files=n.normalize(raw,anchor,schema,**kw);z=json.loads(report)
    conflict=z["conflicts"];c.need(conflict and all(x["correlation"]=="SHARED_GROUP" and x["resolution"]=="UNRESOLVED" for x in conflict),"actual shared conflict")
    c.need(z["roles"]["lyrics"]["status"]=="FAILED" and z["roles"]["chords"]["status"]=="PARTIAL" and z["roles"]["beats"]["status"]=="NOT_RUN","failure/missing isolation")
    c.need({x["observation_id"] for x in z["event_refs"].values()}=={"fixed"} and z["observations"]["oracle"]["event_count"]>0,"alternative not selected")
    c.need(snapshot==original_snapshot and z["preseal"]["unavailable"]==snap["unavailable"],"immutable snapshot")
    producer=c.canonical(dict(format="audio-kg-p08-producer/1",head=head,assets={str(P(__file__).relative_to(ROOT)):c.file_sha(P(__file__))},acceptedClaims=0))
    target=root/"staged";target.mkdir();native=NativeClock(path,s)
    staged=stage.stage(target,path,native,CONTRACT,raw,anchor,report,files,producer_head=head,producer_manifest=producer,**kw)
    c.need(stage.read_staged(target,anchor,n.sha(report),schema,authorize=kw["authorize"],verify_receipt=verify)==staged,"actual fixture staged reopen")
    neg=[]
    def reject(label,fn):
        try:fn()
        except ValueError:neg.append(label)
        else:raise AssertionError(label)
    import copy
    def changed(p):
        q=c.canonical(p);return n.normalize(q,n.sha(q),schema,read_blob=blobs.get,authorize=lambda x:x==q,verify_receipt=verify)
    bad=copy.deepcopy(plan);bad["preseal"]["later"]["lyrics"]=bad["preseal"]["later"].pop("oracle-chords")
    reject("later_shadows_unavailable",lambda:changed(bad))
    bad=copy.deepcopy(plan);bad["preseal"]["supplied"]["source-clock"]=dict(observation_id="oracle",sha256=b["payload_sha256"])
    reject("later_replaces_supplied",lambda:changed(bad))
    reject("snapshot_authority",lambda:n.normalize(raw,anchor,schema,**dict(kw,verify_receipt=lambda row,*v:row["role"]!="preseal_snapshot" and verify(row,*v))))
    reject("locator_authority",lambda:n.normalize(raw,anchor,schema,**dict(kw,verify_receipt=lambda row,*v:row["role"]!="preseal_locator" and verify(row,*v))))
    bad=copy.deepcopy(plan);bad["selected"]["lyrics"]=["failed-lyrics"]
    reject("failed_selected",lambda:changed(bad))
    if consume is not None:consume(root,target,staged,raw,verify,snap)
    print("P08_CONSTRUCTED_CONTROL",json.dumps(dict(source_sha256=s,clock=clock,scope="LOCAL_CONSTRUCTED_SOURCE_NO_PROVIDER",snapshot_sha256=sh,encoded_audio_sha256=n.sha(audio),encoded_audio_bytes=len(audio),
        mapping_sha256=n.sha(mapping),supplied=len(snap["evidence"]),later=len(z["preseal"]["later"]),unavailable=len(snap["unavailable"]),
        feature_sha256=static["feature_sha256"],static_sha256=n.sha(st),oracle_sha256=n.sha(su),fixed_events=len(static["rows"]),alternative_events=len(supplement["rows"]),
        conflicts=len(conflict),conflict_frames=sum(x["interval"][1]-x["interval"][0] for x in conflict),selected="fixed",actual_route=static["actual_route"],alternative_scope="CONSTRUCTED_ORACLE_ONLY",
        staged=staged,negative_controls=neg,failed_lyrics="INJECTED_NOT_ACTUAL_PROVIDER",wall_seconds=time.monotonic()-t,provider_calls=0,acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="p08-constructed-") as d:run(P(d),sys.argv[1])
