"""P08 actual retained source event normalization, private read-only control.

Use R04 actual validated cross-component evidence, and recheck the original
source, local P04 artifacts and P05 sealed index. No DSP, no semantic audio.
"""
import pathlib,sys,json,time,hashlib,tempfile
import sap
import sap_v2_contract as c
import pipeline_v2_normalize as n
import p05_r04_consumption_witness as h5
import pipeline_v2_retained_text as h6
import pipeline_v2_normalization_quality as q
import p03_consumer_handoff as h3
import scoped_delivery as delivery
from r01i_retained_readback import PINS
from source_clock import NativeClock
import p08_staged_output as stage
import p08_optional_observation as optional
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3];D=ROOT/"docs/architecture/v020/sap-v2"
SCHEMA=ROOT/"docs/architecture/v020/song-assets/records.schema.json"
def run(w,producer_head,consume=None,consume_technical=None):
    t=time.monotonic();old=w/"t05-execution-7408431366"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","admission")
    c.need(c.file_sha(w/"t05-live-candidate-7f8ca05.private.json")=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","manifest")
    files=json.loads((old/"sources/manifest.json").read_bytes())["files"]
    allowed={x["sha256"] for x in json.loads((w/"t05-live-candidate-7f8ca05.private.json").read_bytes())["sources"]}
    c.need(len(files)==len(allowed)==2 and {x["sha256"] for x in files}==allowed,"source set")
    for x in files:c.need(c.file_sha(sap.safe(old/"sources",x["file"]))==x["sha256"],"actual source")
    a3=json.loads((D/"P03-CONSUMER-HANDOFF-RESULT.json").read_bytes())
    n3=json.loads((D/"P03-NATIVE-ASSET-DELTA-RESULT.json").read_bytes())
    p07raw=(D/"P07-RETAINED-OBSERVATION-RESULT.json").read_bytes();p07=json.loads(p07raw)
    c.need(p07["exit"]==0 and p07["result"]["source_clips_verified"]==32 and p07["acceptedClaims"]==0,"P07 retained evidence")
    c.need(optional.project(None,None,next(iter(allowed)),dict(sample_rate_hz=44100,frame_count=1,source_channels=2),verify=None) is None,"optional absent")
    a4=json.loads((D/"P04-CONSUMER-HANDOFF-RESULT.json").read_bytes())
    cross=json.loads((D/"R04-CROSS-COMPONENT-RESULT.json").read_bytes())
    c.need(cross["exit"]==0 and cross["acceptedClaims"]==0,"R04 actual disposition")
    replay,_=h5.pinned(ROOT,"P05-CANDIDATE-RETAINED-REPLAY-RESULT.json")
    seals,_=h5.pinned(ROOT,"P05-REAL-SOURCE-LOCAL-SAP-RESULT.json")
    schema=SCHEMA.read_bytes();results=[]
    codepaths=["pipelines/music-analysis/song_assets/"+x for x in ("pipeline_v2_normalize.py","pipeline_v2_normalization_quality.py","p08_staged_output.py","p08_optional_observation.py")]+["tools/music-analysis/research/p08_retained_normalization_control.py"]
    producer=c.canonical(dict(format="audio-kg-p08-producer/1",head=producer_head,assets={p:c.file_sha(ROOT/p) for p in codepaths},acceptedClaims=0))
    d=w/"t05-redispatch-7413398464";U=d/"sap-successor-23804e2";B=d/"gemini-drive-dev-v1";Q=B/"sap-g01-g02-v1";A=B/"actual-return-v1"
    c.need(c.file_sha(Q/"manifest.json")=="1b53b4e22068a55f23000ebfd9f416bcb7cfde0a4ae5441bd728bdc559930df8","original text manifest")
    pins={"G01":"c4119a9fa323e5da7817615f9d51bd8d3771e9e7a75f78d3b39d48898b9e033e","G02":"efc6601916f7c3a56b0a8d3f07fa05203012b9f39b0c9d30d3fcd165f7a93325"}
    texts={}
    for item in sap.read_json(Q/"manifest.json")["rows"]:
        root=next(x for x in (U/"published").glob("*/*") if x.name==item["build"])
        brief=sap.safe(root,"evidence/evidence-brief.json").read_bytes()
        source=json.loads(brief)["content_sha256"];c.need(source in allowed and source not in texts,"text source")
        texts[source]=(item,root,brief)
    c.need(set(texts)==allowed,"actual text set")
    for row in a4["rows"]:
        blobs={};approved={}
        def put(raw):
            h=n.sha(raw);blobs[h]=raw;return h
        raw4=row["raw"].encode();z4=json.loads(raw4);s=z4["source_sha256"];clock=z4["clock"]
        c.need(s in allowed and n.sha(raw4)==row["sha256"],"P04 receipt")
        x=next(x for x in cross["result"]["rows"] if x["components"]["P04"]["evidence_sha256"]==row["sha256"])
        c.need(x["clock"]==clock,"R04 clock")
        row3=next(y for y in a3["rows"] if json.loads(y["raw"])["source_sha256"]==s)
        raw3=row3["raw"].encode();z3=json.loads(raw3)
        c.need(n.sha(raw3)==row3["sha256"]==x["components"]["P03"]["evidence_sha256"] and z3["clock"]==clock,"P03 R04 binding")
        seal=next(y for y in seals["rows"] if y["source_sha256"]==s)
        rr=next(y for y in replay["rows"] if y["source_sha256"]==s)
        z5=h5.witness(w,seal,rr);root5=w/seal["local_locator"]
        c.need(z5["seal_sha256"]==x["components"]["P05"]["evidence_sha256"],"P05 R04 seal")
        root4=w/row["local_locator"];c.need(root4.resolve().is_relative_to(w.resolve()),"P04 scope")
        plan=dict(format="audio-kg-p08-normalization-plan/2",source_sha256=s,clock=clock,schema_sha256=n.sha(schema),
            observations=[],selected={},alignment=None,preseal=None,numeric=[],historical_text=None,acceptedClaims=0)
        def add(role,method,receipt,data,interval):
            oid=method+"-"+role
            q=dict(id=oid,role=role,source_sha256=s,clock=clock,interval=interval,status="PARTIAL",reason="retained limited candidate",receipt_sha256=put(receipt),payload_sha256=put(data),method=method,correlation_group=method)
            approved[oid]=c.canonical(q);plan["observations"].append(q)
            if role in n.KINDS:plan["selected"][role]=[oid]
            if role in ("acoustic","pitch","timbre"):plan["numeric"].append(oid)
        alias3=row3["alias"];align=next(y for y in n3["rows"] if y["alias"]==alias3)
        bundle=(D/("P03-DELIVERY-"+alias3[-2:]+".json")).read_bytes();pin=n.sha(bundle)
        binding=row3["binding"].encode()
        permit=lambda h,r:h==pin and r["source_sha256"]==s
        c.need(h3.make(d/"arm",bundle,pin,align["raw"].encode(),align["sha256"],binding,n.sha(binding),alias3,
            authorize=permit,authorize_receipts=lambda pins,req:pins==PINS and set(req["inputs"])=={"admitted-01","admitted-02"})==raw3,"P03 actual handoff reconstruction")
        stemmanifest=json.loads(delivery.verify(bundle,pin,authorize=permit)["stem_manifest"])
        c.need(stemmanifest["clock"]==clock and stemmanifest["source_sha256"]==s and stemmanifest["acceptedClaims"]==0,"P03 stem manifest")
        stem_bytes=0
        for track,stem in sorted(stemmanifest["assets"].items()):
            path=sap.safe(d/"arm",stem["locator"])
            c.need(c.file_sha(path)==stem["sha256"] and path.stat().st_size==stem["bytes"] and stem["waveform"]["mapping"]=="NATIVE_GEOMETRY_ONLY","actual stem pin")
            add(stem["role"],"P03",raw3,c.canonical(dict(format="audio-kg-p08-stem-reference/1",source_sha256=s,clock=clock,asset=stem,manifest_sha256=n.sha(c.canonical(stemmanifest)),acceptedClaims=0)),stem["source_interval"])
            stem_bytes+=stem["bytes"]
        for a in z4["artifacts"]:
            data=sap.safe(root4,a["path"]).read_bytes()
            c.need(n.sha(data)==a["sha256"] and len(data)==a["bytes"],"P04 actual payload")
            add(a["id"],"P04",raw4,data,z4["interval"])
        sealraw=sap.safe(root5,"seal.json").read_bytes()
        c.need(n.sha(sealraw)==seal["seal_sha256"],"P05 actual seal bytes")
        for role,path in (("notes","events/notes.jsonl"),("activity","events/activity.jsonl"),("pitch","features/pitch.npz"),("timbre","features/timbre.npz"),("metadata","metadata.json")):
            add(role,"P05",sealraw,sap.safe(root5,path).read_bytes(),z5["interval_native_frames"])
        item,root,brief=texts[s];name=item["song"];response=A/(name+".json")
        c.need(c.file_sha(response)==pins[name],"P06 response pin")
        def auth(raw):
            z=json.loads(raw);return (z["source_sha256"],z["seal_sha256"],z["task_sha256"],z["response_sha256"],z["scope"])==(s,item["seal"],item["task_sha256"],pins[name],"RETAINED_TEXT_ONLY")
        args=(root,item["seal"],Q/item["task"],item["task_sha256"],response,pins[name],SCHEMA.parent)
        kw6=dict(expected_source_sha=s,authorize=auth)
        textreport,children=h6.import_retained(*args,**kw6)
        c.need(n.sha(textreport)==x["components"]["P06"]["evidence_sha256"] and h6.readback(*args,textreport,children,**kw6)==textreport,"P06 exact retained report")
        db=sap.ro(root/"manifest.sqlite")
        try:
            artifacts={i:(p,h) for i,p,h in db.execute("SELECT id,path,sha256 FROM artifact")}
            def actual_artifact(id,h):
                return id in artifacts and artifacts[id][1]==h and c.file_sha(sap.safe(root,artifacts[id][0]))==h
            textmap=q.legacy_text_map(s,clock,brief,(Q/item["task"]).read_bytes(),textreport,children,resolve_artifact=actual_artifact)
        finally:db.close()
        for role in ("review","adaptation"):add(role,"P06",textreport,children[role],None)
        plan["historical_text"]=dict(map_sha256=put(textmap),review_id="P06-review",adaptation_id="P06-adaptation")
        ar=z3["technical_alignment"];m=c.canonical(z3["technical_mapping"]);arraw=c.canonical(ar)
        plan["alignment"]=dict(receipt=ar,mapping_sha256=put(m),receipt_blob_sha256=put(arraw))
        def verify(row,receipt,payload):
            if row["role"]=="historical_text_map":return row["source_sha256"]==s and row["clock"]==clock and receipt==textreport and payload==textmap
            if row["role"]=="technical_alignment":return row["source_sha256"]==s and row["clock"]==clock and receipt==arraw and payload==m
            return approved.get(row["id"])==c.canonical(row) and n.sha(receipt)==row["receipt_sha256"] and n.sha(payload)==row["payload_sha256"]
        raw=c.canonical(plan);anchor=n.sha(raw)
        kw=dict(read_blob=blobs.get,authorize=lambda p:p==raw,verify_receipt=verify)
        report,assets=n.normalize(raw,anchor,schema,**kw);z=json.loads(report)
        # Write and read actual private staged candidate bytes; not an SAP index or publication.
        with tempfile.TemporaryDirectory(prefix="p08-normalized-") as temp:
            dest=P(temp);(dest/"report.json").write_bytes(report)
            for role,data in assets.items():(dest/(role+".jsonl")).write_bytes(data)
            fresh={k:(dest/(k+".jsonl")).read_bytes() for k in assets}
            c.need(n.readback(raw,anchor,schema,(dest/"report.json").read_bytes(),fresh,**kw)==z,"actual normalized readback")
            src=sap.safe(old/"sources",next(f["file"] for f in files if f["sha256"]==s))
            native=NativeClock(src,s,duration="long-360",keep_pcm=consume is not None)
            prior=sap.read_json(root5/"evidence/build-plan.json")
            c.need(native.receipt==prior["input_pins"]["native_clock"],"fresh native clock equals sealed")
            if consume_technical is not None:consume_technical(row["alias"],src,native,SCHEMA.parent,raw,blobs.get,verify,producer)
            target=dest/"staged";target.mkdir()
            staged=stage.stage(target,src,native,SCHEMA.parent,raw,anchor,report,assets,producer_head=producer_head,
                producer_manifest=producer,**kw)
            consumer_kw=dict(authorize=kw["authorize"],verify_receipt=kw["verify_receipt"])
            c.need(stage.read_staged(target,anchor,n.sha(report),schema,**consumer_kw)==staged,"P08 independent staged reopening")
            # Corrupt actual indexed event, ensure readback denies then restore.
            event=target/"events/beats.jsonl";saved=event.read_bytes()
            try:
                event.write_bytes(saved+b"x")
                try:stage.readback(target,raw,anchor,report,assets,schema,**kw)
                except ValueError:pass
                else:raise AssertionError("P08 corrupt event accepted")
            finally:event.write_bytes(saved)
            c.need(stage.readback(target,raw,anchor,report,assets,schema,**kw)==staged,"P08 restored staged readback")
            rejects=[]
            def reject(label,fn):
                try:fn()
                except ValueError:rejects.append(label)
                else:raise AssertionError(label)
            reject("wrong_anchor",lambda:stage.read_staged(target,"0"*64,n.sha(report),schema,**consumer_kw))
            reject("current_authority",lambda:stage.read_staged(target,anchor,n.sha(report),schema,authorize=lambda _:False,verify_receipt=kw["verify_receipt"]))
            reject("receipt_authority",lambda:stage.read_staged(target,anchor,n.sha(report),schema,authorize=kw["authorize"],verify_receipt=lambda *a:False))
            extra=target/"unindexed.json";extra.write_bytes(b"{}")
            try:reject("unindexed_artifact",lambda:stage.read_staged(target,anchor,n.sha(report),schema,**consumer_kw))
            finally:extra.unlink()
            c.need(stage.read_staged(target,anchor,n.sha(report),schema,**consumer_kw)==staged,"P08 final independent staged reopening")
            if consume is not None:consume(row["alias"],target,src,native,anchor,n.sha(report),schema,consumer_kw)
        c.need(z["roles"]["lyrics"]["status"]=="NOT_RUN" and z["quality"]["independent_music_accuracy"]=="NOT_ASSESSED","quality boundary")
        h=z["historical_text"];c.need(h["direct_references"] in (59,60) and z["roles"]["review"]["status"]==z["roles"]["adaptation"]["status"]=="PARTIAL","historical text scope")
        nq=z["numeric_quality"];c.need(nq["P05-pitch"]["valid_windows"]==z5["pitch"]["valid_windows"] and nq["P05-timbre"]["valid_windows"]==z5["timbre"]["valid_windows"],"actual numeric masks")
        results.append(dict(alias=row["alias"],clock=clock,plan_sha256=anchor,report_sha256=n.sha(report),
            observations=len(z["observations"]),normalized_event_counts={k:z["roles"][k]["event_count"] for k in assets},
            normalized_bytes=sum(len(v) for v in assets.values()),role_states={k:v["status"] for k,v in z["roles"].items()},
            event_refs=len(z["event_refs"]),conflicts=len(z["conflicts"]),alignment_sha256=ar["receipt_sha256"],
            P05_pitch_valid_windows=z5["pitch"]["valid_windows"],P05_timbre_valid_windows=z5["timbre"]["valid_windows"],
            stem_bytes_verified=stem_bytes,stem_roles=4,staged=staged,corrupt_event_rejected=True,staged_reopen_controls=rejects,producer_manifest_sha256=n.sha(producer),optional_P07="NOT_RUN_NO_VERIFIED_SOURCE_MAPPING",retained_text_status="PARTIAL_TEXT_ONLY",text_map_sha256=n.sha(textmap),supplied_cards=len(h["supplied_cards"]),direct_references=h["direct_references"],change_scope_references=len(h["references"])-h["direct_references"],numeric_quality=nq,event_coverage=z["event_coverage"],quality=z["quality"],acceptedClaims=0))
    c.need(len(results)==2,"two sources")
    print("P08_ACTUAL_NORMALIZATION",json.dumps(dict(rows=results,elapsed_seconds=time.monotonic()-t,
        actual_dsp_calls=0,native_clock_decodes=2,provider_calls=0,external_transfer=False,acceptedClaims=0),sort_keys=True,allow_nan=False),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),sys.argv[2])
