"""Reopen actual retained GPU and P05 delivery; no DSP or authority escalation.
The GPU arm is historical and stays separate. P05 direct scoped evidence is
NOT a fabricated P09A terminal. This adapter binds both to the source.
"""
import pathlib,json,sqlite3
import sap
import sap_v2_contract as c
import pipeline_v2_stem_assets as stems
from pipeline_v2_trial_budget import sha
P=pathlib.Path
GPU_PIN="ebad13a1ecdb80488ff64de3bd92fdcb08ab46bc12e3dbd315d74646355f033b"
FEATURE_RECIPE="375c83e6bdf6014d7af42636490acd7c3cbe2d304fa8e648d3d6ace6e69922a8"
FEATURE_PAYLOAD="372fb1a87ee15df8a255eaabbe2869e011513537b039b9e927d20952daa27251"
FEATURE_HASHES={"events/activity.jsonl":"74c904707cb9d3ff1262414c3a34374c2ccd555262e60825b6c276c415c9f0a6",
"events/notes.jsonl":"20b875b66180673c550530abf096c1a429fe61b9939717f27f34fc9793c3a458",
"evidence/p05-payload.json":FEATURE_PAYLOAD,"features/pitch-frames.npz":"e5ef22893e06986d2ebc7099d5014763e3fc7802669b112b444f0147dfc21a29",
"features/pitch.npz":"f1e63c24bf1befdb423ad9b5803ffb28275db662f6bba00b7aae7e75fcc6cfce","features/timbre.npz":"fb749ed4028f74fa34d589b4db1438118c7cf48cc850d5d9ef97eb28eb510321"}

def open_retained(w,source,*,authorize):
    w=P(w);root=w/"p09-gpu-255-415f072a";c.need(not root.is_symlink() and root.stat().st_mode&0o077==0,"P09 retained GPU root")
    raw=sap.safe(root,"delivery-receipt.json").read_bytes();c.need(sha(raw)==GPU_PIN,"P09 retained GPU anchor");g=json.loads(raw)
    c.need(g["source_sha256"]==source["content_sha256"] and authorize(source) is True,"P09 retained current source")
    def read(h):
        v=sap.safe(root,"objects/"+h).read_bytes();c.need(sha(v)==h,"P09 retained object");return v
    gt=read(g["terminal_sha256"]);t=json.loads(gt);e=json.loads(read(t["evidence_sha256"]))
    c.need(t["state"]=="DONE" and e["observed"]==g["observed"] and e["stem_asset_sha256"]==g["asset_sha256"] and e["receipt_sha256"]==g["receipt_sha256"],"P09 retained GPU terminal evidence")
    manifest=read(g["asset_sha256"]);m=json.loads(manifest)
    c.need(m["source_sha256"]==source["content_sha256"] and m["clock"]==g["clock"],"P09 retained stem source")
    paths={"stem_"+k:sap.safe(root,v["locator"]) for k,v in m["assets"].items()}
    hand=stems.sap_handoff(manifest,g["asset_sha256"],root,authorize=lambda h,z:h==g["asset_sha256"] and z==m and authorize(source) is True)
    c.need(hand==read(g["handoff_sha256"]),"P09 retained stem handoff")
    d=root/"p05-fresh-features";f=sap.read_json(d/"observation.json");recipe=(d/"recipe.json").read_bytes()
    c.need(sha(recipe)==f["recipe_sha256"]==FEATURE_RECIPE and f["payload_sha256"]==FEATURE_PAYLOAD and f["gpu_delivery_sha256"]==GPU_PIN and f["gpu_terminal_sha256"]==g["terminal_sha256"] and f["manifest_sha256"]==g["asset_sha256"] and f["clock"]==g["clock"] and f["source_sha256"]==g["source_sha256"] and f["interval"]==[0,8*g["clock"]["sample_rate_hz"]],"P09 retained P05 dependencies")
    assets={k:sap.safe(d,k).read_bytes() for k in FEATURE_HASHES}
    c.need(set(f["artifacts"])==set(assets) and all(sha(v)==FEATURE_HASHES[k]==f["artifacts"][k]["sha256"] and len(v)==f["artifacts"][k]["bytes"] for k,v in assets.items()),"P09 retained P05 artifact pins")
    ft=c.canonical(dict(format="audio-kg-p09-retained-direct-stage-evidence/1",stage="stem_cpu",status="SCOPED_DIRECT_EXECUTION_NOT_LEDGER_TERMINAL",execution_job="job_01M9787B9B007NX2W627WNTDF2",recipe_sha256=FEATURE_RECIPE,payload_sha256=FEATURE_PAYLOAD,artifacts=FEATURE_HASHES,acceptedClaims=0))
    def verify(stage,z,terminal):
        if authorize(source) is not True:return False
        if stage=="demucs":
            if z!=g or terminal!=gt:return False
            db=sap.ro(root/"unified.sqlite")
            try:row=db.execute("SELECT state,terminal,receipt FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(g["arm_sha256"],e["identity"])).fetchone()
            finally:db.close()
            return row==("DONE",gt,t["reservation_sha256"]) and all(c.file_sha(v)==g["stem_sha256"][k.removeprefix("stem_")] for k,v in paths.items())
        if stage=="stem_cpu":
            return z==f and terminal==ft and c.file_sha(d/"recipe.json")==FEATURE_RECIPE and all(c.file_sha(d/k)==h for k,h in FEATURE_HASHES.items())
        return False
    return dict(gpu=g,gpu_terminal=gt,feature=f,feature_terminal=ft,manifest=manifest,assets=assets,stem_files=paths),verify
