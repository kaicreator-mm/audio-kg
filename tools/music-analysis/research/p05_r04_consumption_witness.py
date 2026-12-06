"""R04 handoff witness from existing private P05 seals; no role promotion.

Keep source-local validity distinct from external model evidence. This runner
does not execute DSP, modify the sealed package, or infer real-source SI-SDR.
"""
import hashlib,json,pathlib,sys,sqlite3,time
import numpy as np
import sap
import sap_v2_contract as c
P=pathlib.Path
D="docs/architecture/v020/sap-v2/"
PINS={"P05-CANDIDATE-RETAINED-REPLAY-RESULT.json":"8e3fbbf5e85495d34f025c5803c6ad998c027301",
      "P05-REAL-SOURCE-LOCAL-SAP-RESULT.json":"9c31efa74efa82a29db75f934962b60c93090b22",
      "P05-SISEC18-DEMUCS-REFERENCE-RESULT.json":"4b0c7ac67a42d8ca808e084c3056ccc6846c3b08"}
def pinned(repo,n):
    b=(repo/D/n).read_bytes()
    sap.need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==PINS[n],"receipt blob drift")
    x=json.loads(b);sap.need(x["acceptedClaims"]==0,"unexpected receipt claims")
    return x,sap.digest(b)
def witness(w,seal,replay):
    sap.need(seal["source_sha256"]==replay["source_sha256"] and seal["alias"]==replay["alias"],"cross-source receipt")
    root=w/seal["local_locator"];sap.need(root.resolve().is_relative_to(w.resolve()) and not root.is_symlink(),"local scope")
    sap.need(sap.verify(root,seal["seal_sha256"])==seal["build_id"],"sealed identity")
    report=c.read_indexed_output(root,None)
    sap.need(report["status"]=="PARTIAL" and report["missing_required"]==seal["missing_required"],"unexpected coverage")
    p=sap.read_json(root/"evidence/p05-payload.json")
    sap.need(sap.file_sha(root/"evidence/p05-payload.json")==replay["payload_sha256"] and p["acceptedClaims"]==0,"payload identity")
    # Read actual masks from indexed arrays, rather than trusting counts.
    with np.load(root/"features/pitch.npz",allow_pickle=False) as q:
        pv=q["valid"].copy();hz=q["hz"].copy()
    with np.load(root/"features/timbre.npz",allow_pickle=False) as q:
        tv=q["valid"].copy();desc=q["descriptor"].copy()
    with np.load(root/"features/pitch-frames.npz",allow_pickle=False) as q:
        raw=q["raw_valid"].copy();valid=q["valid"].copy();f=q["f0_hz"].copy();rf=q["raw_f0_hz"].copy()
    sap.need(pv.dtype==tv.dtype==raw.dtype==valid.dtype==np.bool_ and pv.shape==tv.shape==(8,) and raw.shape==valid.shape==(224,),"mask geometry")
    sap.need(np.array_equal(pv,[x["pitch_valid"] for x in p["windows"]]) and np.array_equal(tv,[x["descriptor_valid"] for x in p["windows"]]),"payload window masks")
    sap.need(np.array_equal(valid,[x["valid"] for x in p["frames"]]) and np.array_equal(raw,[x["raw_valid"] for x in p["frames"]]),"payload frame masks")
    sap.need(np.all(~valid|raw) and np.array_equal(f[valid],rf[valid]) and np.all(hz[~pv]==0) and np.all(desc[~tv]==0),"mask semantics")
    sap.need((int(pv.sum()),int(tv.sum()),int(raw.sum()),int(valid.sum()))==(replay["pitch_windows"],replay["timbre_windows"],replay["raw_f0_frames"],replay["filtered_f0_frames"]),"receipt count drift")
    db=sap.ro(root/"manifest.sqlite")
    try:
        package=db.execute("SELECT content_sha256,accepted_claims,status FROM package").fetchone()
        sap.need(tuple(package)==(replay["source_sha256"],0,"PARTIAL"),"indexed source")
        notes,activity=map(lambda k:db.execute("SELECT count(*) FROM part WHERE kind=?",(k,)).fetchone()[0],("note","activity"))
        sap.need((notes,activity)==(replay["counts"]["note"],replay["counts"]["activity"]),"event count drift")
        sap.need(not db.execute("SELECT 1 FROM part WHERE state='INDEPENDENTLY_VERIFIED' LIMIT 1").fetchone(),"unexpected knowledge promotion")
        sap.need(not db.execute("SELECT 1 FROM rights WHERE status='PERMITTED' LIMIT 1").fetchone(),"unexpected rights grant")
    finally:db.close()
    roles={k:dict(status=v["status"],witness_sha256=v["witness_sha256"]) for k,v in report["roles"].items()}
    sap.need(set(roles)==set(c.ROLES) and not any(v["status"]=="AVAILABLE" for v in roles.values()),"unexpected role availability")
    return dict(alias=seal["alias"],source_sha256=seal["source_sha256"],seal_sha256=seal["seal_sha256"],build_id=seal["build_id"],
      interval_native_frames=p["native_interval"],role_status=roles,missing_required=report["missing_required"],
      pitch=dict(valid_windows=int(pv.sum()),windows=len(pv),raw_frames=int(raw.sum()),filtered_frames=int(valid.sum()),
        consumption="ABSTAIN_WINDOW_PITCH" if not pv.any() else "CANDIDATE_VALID_WINDOWS_ONLY"),
      timbre=dict(valid_windows=int(tv.sum()),windows=len(tv),consumption="ABSTAIN_WINDOW_TIMBRE" if not tv.any() else "CANDIDATE_VALID_WINDOWS_ONLY",singer_asset="NOT_QUALIFIED"),
      notes=dict(count=notes,consumption="PROVISIONAL_HOP_CELL_ONLY"),activity=dict(count=activity,consumption="MEASURED_ON_ESTIMATED_STEMS"),
      stem_reference_quality="NOT_ASSESSED_FOR_THIS_SOURCE",acceptedClaims=0)
def run(w,repo):
    replay,rh=pinned(repo,"P05-CANDIDATE-RETAINED-REPLAY-RESULT.json");seals,sh=pinned(repo,"P05-REAL-SOURCE-LOCAL-SAP-RESULT.json");ref,eh=pinned(repo,"P05-SISEC18-DEMUCS-REFERENCE-RESULT.json")
    by={r["alias"]:r for r in replay["rows"]};rows=[witness(w,r,by[r["alias"]]) for r in seals["rows"]]
    sap.need(len(rows)==2 and len({r["source_sha256"] for r in rows})==2,"two distinct sources")
    # Independent reference evidence is about the tested checkpoint/recipe,
    # never inserted into a private source's quality field.
    m=ref["result"];sap.need(m["device"]=="cpu" and len(m["rows"])==1 and m["acceptedClaims"]==0,"reference scope")
    a=m["rows"][0];metrics={k:dict(si_sdr_db=v["si_sdr"]["db"],mix_baseline_db=a["baseline"][k]["db"],state=v["si_sdr"]["state"]) for k,v in a["metrics"]["stems"].items()}
    negatives=[]
    for label,seal,rr in (("cross_source",seals["rows"][0],replay["rows"][1]),("wrong_seal",dict(seals["rows"][0],seal_sha256="0"*64),replay["rows"][0]),
                         ("wrong_mask_receipt",seals["rows"][0],dict(replay["rows"][0],pitch_windows=8))):
        try:witness(w,seal,rr)
        except ValueError:negatives.append(label)
        else:raise AssertionError(label)
    result=dict(format="audio-kg-p05-r04-consumption-witness/1",scope="ADAPTATION_EVALUATION_ONLY",source_receipts=dict(replay_sha256=rh,seals_sha256=sh,reference_sha256=eh),
        reference=dict(checkpoint_sha256=m["checkpoint_sha256"],device=m["device"],frames=a["frames"],reference_members=1,
          relative_residual=a["metrics"]["reconstruction"]["relative_residual"],per_role=metrics,transfer="NO_SOURCE_SPECIFIC_QUALITY_OR_ROLE_AVAILABILITY_TRANSFER",rights="EDUCATIONAL_EVALUATION_ONLY"),
        rows=rows,negative_tests=negatives,acceptedClaims=0)
    print("P05_R04_CONSUMPTION_WITNESS",json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
if __name__=="__main__":run(*(P(x) for x in sys.argv[1:]))
