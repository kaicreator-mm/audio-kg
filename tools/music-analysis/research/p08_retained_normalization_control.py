"""P08 actual retained source event normalization, private read-only control.

Use R04 actual validated cross-component evidence, and recheck the original
source, local P04 artifacts and P05 sealed index. No DSP, no semantic audio.
"""
import pathlib,sys,json,time,hashlib,tempfile
import sap
import sap_v2_contract as c
import pipeline_v2_normalize as n
import p05_r04_consumption_witness as h5
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3];D=ROOT/"docs/architecture/v020/sap-v2"
SCHEMA=ROOT/"docs/architecture/v020/song-assets/records.schema.json"
def run(w):
    t=time.monotonic();old=w/"t05-execution-7408431366"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","admission")
    c.need(c.file_sha(w/"t05-live-candidate-7f8ca05.private.json")=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","manifest")
    files=json.loads((old/"sources/manifest.json").read_bytes())["files"]
    allowed={x["sha256"] for x in json.loads((w/"t05-live-candidate-7f8ca05.private.json").read_bytes())["sources"]}
    c.need(len(files)==len(allowed)==2 and {x["sha256"] for x in files}==allowed,"source set")
    for x in files:c.need(c.file_sha(sap.safe(old/"sources",x["file"]))==x["sha256"],"actual source")
    a3=json.loads((D/"P03-CONSUMER-HANDOFF-RESULT.json").read_bytes())
    a4=json.loads((D/"P04-CONSUMER-HANDOFF-RESULT.json").read_bytes())
    cross=json.loads((D/"R04-CROSS-COMPONENT-RESULT.json").read_bytes())
    c.need(cross["exit"]==0 and cross["acceptedClaims"]==0,"R04 actual disposition")
    replay,_=h5.pinned(ROOT,"P05-CANDIDATE-RETAINED-REPLAY-RESULT.json")
    seals,_=h5.pinned(ROOT,"P05-REAL-SOURCE-LOCAL-SAP-RESULT.json")
    schema=SCHEMA.read_bytes();results=[]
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
        plan=dict(format="audio-kg-p08-normalization-plan/1",source_sha256=s,clock=clock,schema_sha256=n.sha(schema),
            observations=[],selected={},alignment=None,preseal=None,acceptedClaims=0)
        def add(role,method,receipt,data,interval):
            oid=method+"-"+role
            q=dict(id=oid,role=role,source_sha256=s,clock=clock,interval=interval,status="PARTIAL",reason="retained limited candidate",receipt_sha256=put(receipt),payload_sha256=put(data),method=method,correlation_group=method)
            approved[oid]=c.canonical(q);plan["observations"].append(q)
            if role in n.KINDS:plan["selected"][role]=[oid]
        for a in z4["artifacts"]:
            data=sap.safe(root4,a["path"]).read_bytes()
            c.need(n.sha(data)==a["sha256"] and len(data)==a["bytes"],"P04 actual payload")
            add(a["id"],"P04",raw4,data,z4["interval"])
        sealraw=sap.safe(root5,"seal.json").read_bytes()
        c.need(n.sha(sealraw)==seal["seal_sha256"],"P05 actual seal bytes")
        for role,path in (("notes","events/notes.jsonl"),("activity","events/activity.jsonl"),("pitch","features/pitch.npz"),("timbre","features/timbre.npz"),("metadata","metadata.json")):
            add(role,"P05",sealraw,sap.safe(root5,path).read_bytes(),z5["interval_native_frames"])
        ar=z3["technical_alignment"];m=c.canonical(z3["technical_mapping"]);arraw=c.canonical(ar)
        plan["alignment"]=dict(receipt=ar,mapping_sha256=put(m),receipt_blob_sha256=put(arraw))
        def verify(row,receipt,payload):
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
        c.need(z["roles"]["lyrics"]["status"]=="NOT_RUN" and z["quality"]["independent_music_accuracy"]=="NOT_ASSESSED","quality boundary")
        # No P06 text presented as time-aligned event payload in this slice.
        results.append(dict(alias=row["alias"],clock=clock,plan_sha256=anchor,report_sha256=n.sha(report),
            observations=len(z["observations"]),normalized_event_counts={k:z["roles"][k]["event_count"] for k in assets},
            normalized_bytes=sum(len(v) for v in assets.values()),role_states={k:v["status"] for k,v in z["roles"].items()},
            event_refs=len(z["event_refs"]),conflicts=len(z["conflicts"]),alignment_sha256=ar["receipt_sha256"],
            P05_pitch_valid_windows=z5["pitch"]["valid_windows"],P05_timbre_valid_windows=z5["timbre"]["valid_windows"],
            retained_text_status="OUTSIDE_THIS_SLICE",quality=z["quality"],acceptedClaims=0))
    c.need(len(results)==2,"two sources")
    print("P08_ACTUAL_NORMALIZATION",json.dumps(dict(rows=results,elapsed_seconds=time.monotonic()-t,
        actual_dsp_calls=0,provider_calls=0,external_transfer=False,acceptedClaims=0),sort_keys=True,allow_nan=False),flush=True)
if __name__=="__main__":run(P(sys.argv[1]))
