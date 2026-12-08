"""P09 native mix results -> P08/S03/K01/S04 using existing contracts.

Bounded local candidate delivery, not production qualification. The caller
must authenticate actual terminal/payload, source and code; never infer
authority from a self-consistent staged package.
"""
import base64,json,pathlib
import sap
import sap_v2_contract as c
import pipeline_v2_normalize as n
import p08_staged_output as p08
import s03_indexed_successor as s03
import s03_interval_assets as intervals
import k01_indexed_successor as k01
import s04_publication as pub
import p09_delivery_controller as controller
from source_clock import NativeClock
from p09_native_mix import restore,sha
P=pathlib.Path
NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")

def plan(source,prepared,mix,prepare_terminal,mix_terminal,schema,*,verify_attempt,extra=None,method_prefix="P09-"):
    c.need(method_prefix in ("P09-","E08-RETAINED-","E09-RETAINED-","E10-RETAINED-") and (method_prefix=="P09-" or extra is None),"delivery method scope")
    c.need(callable(verify_attempt) and verify_attempt("prepare",prepared,prepare_terminal) is True and verify_attempt("mix_cpu",mix,mix_terminal) is True,"P09 actual stage receipt authority")
    clock=prepared["prepared"]["clock"];s=source["content_sha256"];o=mix["observation"]
    c.need(prepared["prepared"]["source"]==source and o["source_sha256"]==s and o["clock"]==clock,"P09 delivery scope")
    blobs={};approved={}
    def put(raw):
        h=sha(raw);blobs[h]=raw;return h
    p=dict(format="audio-kg-p08-normalization-plan/2",source_sha256=s,clock=clock,schema_sha256=sha(schema),
        observations=[],selected={},alignment=None,preseal=None,numeric=[],historical_text=None,acceptedClaims=0)
    receipts={"prepare":c.canonical(dict(stage="prepare",terminal=json.loads(prepare_terminal),payload=prepared)),
              "mix_cpu":c.canonical(dict(stage="mix_cpu",terminal=json.loads(mix_terminal),payload=mix))}
    def add(oid,role,stage,raw,scope=None):
        rec=receipts[stage]
        row=dict(id=oid,role=role,source_sha256=s,clock=clock,interval=scope,status="PARTIAL",
            reason="Actual local limited candidate; not independent music truth",receipt_sha256=put(rec),payload_sha256=put(raw),
            method=method_prefix+stage,correlation_group=method_prefix+stage)
        p["observations"].append(row);approved[oid]=(c.canonical(row),stage,rec,raw)
    add("source-clock","metadata","prepare",c.canonical(prepared["prepared"]["native"]))
    add("decoded-quality","production","prepare",c.canonical(prepared["prepared"]["quality"]))
    lo,hi=o["interval"];scope=[lo,hi]
    add("native-acoustic","acoustic","mix_cpu",base64.b64decode(mix["acoustic_base64"],validate=True),scope);p["numeric"]=["native-acoustic"]
    # The full mix payload (including recurrence) remains in the original
    # receipt archive. Do not promote recurrence marks to section events.
    def event(role,rows):
        if not rows:return
        oid="native-"+role;raw=b"".join(c.canonical(x)+b"\n" for x in rows)
        add(oid,role,"mix_cpu",raw,scope);p["selected"][role]=[oid]
    def row(i,kind,a,b,state,v):
        return dict(record_type="event",id="p09-"+kind+"-"+str(i),track="mix",kind=kind,start_frame=a,end_frame=b,state=state,
            provenance_id="p09-native-mix" if method_prefix=="P09-" else method_prefix.lower()+"native-mix",value=v,quality_flags=["NO_INDEPENDENT_REFERENCE"] if state=="CANDIDATE" else ["ABSTAINED"])
    event("beats",[row(i,"beat",a,None,"CANDIDATE",dict(index=i,downbeat=None,bar_index=None,bpm=None)) for i,a in enumerate(o["beats"])])
    event("chords",[row(i,"chord",x["start_frame"],x["end_frame"],"CANDIDATE" if x["label"] else "AMBIGUOUS",
        dict(label=NAMES[x["label"][0]]+":"+x["label"][1] if x["label"] else None,vocabulary="major-minor-triads",score=None,
        label_state="LABEL" if x["label"] else "AMBIGUOUS")) for i,x in enumerate(o["chords"])])
    if extra is not None:
        for stage,z,t in (("demucs",extra["gpu"],extra["gpu_terminal"]),("stem_cpu",extra["feature"],extra["feature_terminal"])):
            c.need(z["source_sha256"]==s and z["clock"]==clock and verify_attempt(stage,z,t) is True,"P09 supplemental stage authority")
            receipts[stage]=c.canonical(dict(stage=stage,terminal=json.loads(t),payload=z))
        manifest=extra["manifest"];g=extra["gpu"];v=extra["feature"];a=extra["assets"]
        c.need(sha(manifest)==g["asset_sha256"]==v["manifest_sha256"] and sha(c.canonical(g))==v["gpu_delivery_sha256"] and sha(extra["gpu_terminal"])==v["gpu_terminal_sha256"],"P09 feature dependency")
        c.need(set(a)==set(v["artifacts"]) and all(sha(raw)==v["artifacts"][k]["sha256"] and len(raw)==v["artifacts"][k]["bytes"] for k,raw in a.items()),"P09 feature assets")
        for k in ("vocals","bass","drums","other"):
            add("native-stem-"+k,"stem_"+k,"demucs",manifest,[0,clock["frame_count"]])
        for role in ("pitch","timbre"):
            oid="native-"+role;add(oid,role,"stem_cpu",a["features/"+role+".npz"],v["interval"]);p["numeric"].append(oid)
        for role in ("notes","activity"):
            key="events/"+role+".jsonl"
            if key in a:
                oid="native-"+role;add(oid,role,"stem_cpu",a[key],v["interval"]);p["selected"][role]=[oid]
        # Preserve dense contour/payload provenance as evidence, not a new canonical feature role.
        add("native-stem-payload","production","stem_cpu",a["evidence/p05-payload.json"],v["interval"])
        add("native-stem-frames","pitch","stem_cpu",a["features/pitch-frames.npz"],v["interval"])
    raw=c.canonical(p)
    def verify(row,receipt,payload):
        entry=approved.get(row.get("id"))
        if entry is None:return False
        expected,stage,rec,data=entry
        z,t={"prepare":(prepared,prepare_terminal),"mix_cpu":(mix,mix_terminal)}.get(stage,(None,None))
        if stage=="demucs":z,t=extra["gpu"],extra["gpu_terminal"]
        if stage=="stem_cpu":z,t=extra["feature"],extra["feature_terminal"]
        return c.canonical(row)==expected and receipt==rec and payload==data and verify_attempt(stage,z,t) is True
    return raw,dict(read_blob=blobs.get,authorize=lambda x:x==raw,verify_receipt=verify)

def deliver(root,pcm_root,source_path,source,prepared,mix,prepare_terminal,mix_terminal,contract,head,producer_assets,*,authorize_source,verify_attempt,extra=None):
    root,contract=map(P,(root,contract))
    c.need(root.is_dir() and not root.is_symlink() and not list(root.iterdir()),"P09 fresh delivery")
    raw,x=restore(pcm_root,source_path,source,prepared,prepared["prepared"]["clock"],authorize_source)
    receipt=prepared["prepared"]["native"]
    native=NativeClock.restore(source_path,receipt,x,authorize=lambda r:r==receipt and verify_attempt("prepare",prepared,prepare_terminal) is True)
    return _deliver(root,source_path,source,native,prepared,mix,prepare_terminal,mix_terminal,contract,head,producer_assets,
                    authorize_source=authorize_source,verify_attempt=verify_attempt,extra=extra,method_prefix="P09-")

def deliver_retained(root,source_path,source,native_receipt,pcm,prepared,mix,prepare_terminal,mix_terminal,contract,head,producer_assets,*,authorize_source,verify_attempt,batch="E08"):
    """Actual retained-input candidate delivery, not a fabricated P09 arm."""
    c.need(batch in ("E08","E09","E10"),"retained delivery batch")
    root,contract=map(P,(root,contract))
    c.need(root.is_dir() and not root.is_symlink() and not list(root.iterdir()),"retained fresh delivery")
    c.need(callable(authorize_source) and authorize_source(source) is True and callable(verify_attempt)
           and verify_attempt("prepare",prepared,prepare_terminal) is True
           and verify_attempt("mix_cpu",mix,mix_terminal) is True,"retained delivery receipt authority")
    c.need(prepared["prepared"]["source"]==source and prepared["prepared"]["native"]==native_receipt
           and prepared["decode_calls"]==0 and mix["input"]["p02_receipt_sha256"]==json.loads(prepare_terminal)["stage_receipt"]["receipt_sha256"]
           and mix["input"]["pcm_sha256"]==native_receipt["decoded_pcm_sha256"],"retained prepare/mix binding")
    native=NativeClock.restore(source_path,native_receipt,pcm,authorize=lambda r:r==native_receipt and verify_attempt("prepare",prepared,prepare_terminal) is True)
    return _deliver(root,source_path,source,native,prepared,mix,prepare_terminal,mix_terminal,contract,head,producer_assets,
                    authorize_source=authorize_source,verify_attempt=verify_attempt,extra=None,method_prefix=batch+"-RETAINED-")

def _deliver(root,source_path,source,native,prepared,mix,prepare_terminal,mix_terminal,contract,head,producer_assets,*,authorize_source,verify_attempt,extra,method_prefix):
    schema=(contract/"records.schema.json").read_bytes()
    plan_raw,kw=plan(source,prepared,mix,prepare_terminal,mix_terminal,schema,verify_attempt=verify_attempt,extra=extra,method_prefix=method_prefix)
    ph=sha(plan_raw);report,files=n.normalize(plan_raw,ph,schema,**kw);rh=sha(report)
    def pm(fmt):return c.canonical(dict(format=fmt,head=head,assets=producer_assets,acceptedClaims=0))
    a=root/"p08";a.mkdir();b=root/"s03";b.mkdir();d=root/"k01";d.mkdir();out=root/"published";out.mkdir(mode=0o700)
    p=p08.stage(a,source_path,native,contract,plan_raw,ph,report,files,producer_head=head,producer_manifest=pm("audio-kg-p08-producer/1"),stem_files=None if extra is None else extra["stem_files"],**kw)
    verify=dict(authorize=kw["authorize"],verify_receipt=kw["verify_receipt"])
    s=s03.stage(a,b,source_path,native,contract,ph,rh,pm("audio-kg-s03-producer/1"),**verify)
    args=(a,b,contract,ph,rh,s["bundle_sha256"],s["producer_sha256"])
    k=k01.stage(a,b,d,source_path,native,contract,ph,rh,s["bundle_sha256"],s["producer_sha256"],pm("audio-kg-k01-producer/1"),**verify)
    def reopen():return k01.readback(a,b,d,contract,ph,rh,s["bundle_sha256"],s["producer_sha256"],k["knowledge_sha256"],k["producer_sha256"],**verify)
    pins={i:k[i] for i in ("build_id","manifest_sqlite_sha256","manifest_md_sha256")}
    sealed,seal=pub.publish(d,out,pins,verify_stage=lambda path,e:path==d and e==pins and reopen()==k)
    c.need(pub.publish(d,out,pins,verify_stage=lambda path,e:path==d and e==pins and reopen()==k)==(sealed,seal),"P09 exact publication reuse")
    v=controller.open_native(root,seal,authorize=lambda a,b,h:authorize_source(source) is True and (a,b,h)==(seal["source_sha256"],seal["build_id"],seal["seal_sha256"]))
    c.need(all(v["roles"][r]["status"]=="NOT_RUN" for r in (("lyrics","review","adaptation","notes","pitch","timbre") if extra is None else ("lyrics","review","adaptation"))),"P09 unavailable lane")
    bundle=(sealed/"evidence/s03-relations.json").read_bytes();rows=json.loads(bundle)["intervals"]
    render=None
    if rows:
        ident=rows[0]["id"];_,render=intervals.render(bundle,sha(bundle),ident,source_path,native,authorize=lambda raw,i:raw==bundle and i==ident and authorize_source(source) is True)
    import sqlite3,catalog
    db=sqlite3.connect(root/"catalog.sqlite")
    try:
        catalog.create(db)
        if method_prefix in ("E08-RETAINED-","E09-RETAINED-","E10-RETAINED-"):
            catalog.register(db,sealed,max_parts=4096,require_complete=True)
            knowledge_count=catalog.verify_complete_kind(db,sealed,"song_knowledge",max_parts=4096)
        else:
            catalog.reconcile(db,out)
            hits=catalog.lookup(db,"song_knowledge",limit=200)
            c.need(all(catalog.resolve(db,seal["source_sha256"],seal["build_id"],x["part_id"])==sealed for x in hits),"P09 actual knowledge catalog")
            knowledge_count=len(hits)
        c.need(knowledge_count==k["knowledge_parts"],"P09 actual knowledge catalog")
    finally:db.close()
    return dict(p08=p,s03=s,k01=k,seal=seal,roles={a:b["status"] for a,b in v["roles"].items()},knowledge_queries=knowledge_count,render=render,acceptedClaims=0)
