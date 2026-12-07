"""Actual fresh GPU result -> P05 features on original source host."""
import json,pathlib,sqlite3,sys,time,resource
import sap_v2_contract as c
import p09_stem_features as stage
P=pathlib.Path
ROOT=P(__file__).resolve().parents[3]
D=ROOT/"docs/architecture/v020/sap-v2"
PIN="ebad13a1ecdb80488ff64de3bd92fdcb08ab46bc12e3dbd315d74646355f033b"
def run(w,evdir):
    root=w/"p09-gpu-255-415f072a"
    c.need(not root.is_symlink() and root.stat().st_mode&0o077==0,"P09 private retained root")
    raw=(root/"delivery-receipt.json").read_bytes();c.need(stage.sha(raw)==PIN,"P09 actual GPU receipt pin");z=json.loads(raw)
    def read(h):
        p=root/"objects"/h;v=p.read_bytes();c.need(stage.sha(v)==h,"P09 object pin");return v
    manifest=read(z["asset_sha256"]);terminal=read(z["terminal_sha256"]);term=json.loads(terminal);e=json.loads(read(term["evidence_sha256"]))
    c.need(e["receipt_sha256"]==z["receipt_sha256"] and e["stem_asset_sha256"]==z["asset_sha256"] and e["handoff_sha256"]==z["handoff_sha256"] and e["observed"]==z["observed"],"P09 GPU actual terminal evidence")
    old=w/"t05-execution-7408431366";mf=w/"t05-live-candidate-7f8ca05.private.json"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895" and c.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","P09 source admission")
    f=next(v for v in json.loads((old/"sources/manifest.json").read_bytes())["files"] if v["sha256"]==z["source_sha256"])
    c.need(z["source_sha256"] in {v["sha256"] for v in json.loads(mf.read_bytes())["sources"]},"P09 admitted source")
    source=old/"sources"/f["file"];c.need(not source.is_symlink() and source.resolve().parent==(old/"sources").resolve() and c.file_sha(source)==z["source_sha256"],"P09 source bytes")
    db=sqlite3.connect(root/"unified.sqlite")
    try:
        row=db.execute("SELECT state,terminal,receipt FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(z["arm_sha256"],e["identity"])).fetchone()
        c.need(row==("DONE",terminal,term["reservation_sha256"]),"P09 actual GPU terminal")
        legacy=json.loads((D/"P05-FIRST-ADAPTATION-RESULT.json").read_bytes())["rows"][0]["binding"].encode()
        candidate=(D/"P05-CANDIDATE-SCOPED-BINDING.json").read_bytes();schema=(ROOT/"docs/architecture/v020/song-assets/records.schema.json").read_bytes()
        args=(root,raw,PIN,manifest,terminal,legacy,candidate,schema,0,8*z["clock"]["sample_rate_hz"])
        auth=lambda h,v,t,i:h==PIN and v==z and t==term and i==[args[-2],args[-1]] and c.file_sha(source)==z["source_sha256"] and db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(z["arm_sha256"],e["identity"])).fetchone()==("DONE",terminal)
        kw=dict(authorize=auth,read_evidence=lambda h:(evdir/h).read_bytes())
        t0=time.monotonic();result,recipe,assets=stage.analyze(*args,**kw);elapsed=time.monotonic()-t0
        prior=json.loads((D/"P05-CANDIDATE-RETAINED-REPLAY-RESULT.json").read_bytes())["rows"][0]
        c.need(prior["source_sha256"]==result["source_sha256"] and set(result["artifacts"])==set(prior["artifacts"]) and all(v["sha256"]==prior["artifacts"][k]["sha256"] for k,v in result["artifacts"].items()),"P09 new actual P05 result parity")
        neg=[]
        for label,a,k in (("denied_authority",args,dict(kw,authorize=lambda *a:False)),("wrong_gpu_anchor",args[:2]+("0"*64,)+args[3:],kw),("wrong_manifest",args[:3]+(b"{}",)+args[4:],kw),("out_of_scope",args[:-1]+(9*z["clock"]["sample_rate_hz"],),kw)):
            try:stage.analyze(*a,**k)
            except ValueError:neg.append(label)
            else:raise AssertionError(label)
        dest=root/"p05-fresh-features";c.need(not dest.exists(),"P09 fresh P05 output");dest.mkdir(mode=0o700)
        for name,v in assets.items():
            p=dest/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True);p.write_bytes(v);c.need(c.file_sha(p)==result["artifacts"][name]["sha256"],"P09 actual feature readback")
        (dest/"recipe.json").write_bytes(recipe);(dest/"observation.json").write_bytes(c.canonical(result))
        p=json.loads(assets["evidence/p05-payload.json"])
        print("P09_STEM_ACTUAL",json.dumps(dict(result,wall_seconds=elapsed,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            raw_f0_frames=sum(x["raw_valid"] for x in p["frames"]),filtered_f0_frames=sum(x["valid"] for x in p["frames"]),
            pitch_windows=sum(x["pitch_valid"] for x in p["windows"]),timbre_windows=sum(x["descriptor_valid"] for x in p["windows"]),
            exact_prior_artifact_parity=True,negative_controls=neg,output_root="p09-gpu-255-415f072a/p05-fresh-features",gpu_calls=0,asr_calls=0,provider_calls=0),sort_keys=True),flush=True)
    finally:db.close()
if __name__=="__main__":run(P(sys.argv[1]),P(sys.argv[2]))
