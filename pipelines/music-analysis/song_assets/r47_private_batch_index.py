"""Private delivery index for the closed U02 two-track batch. No audio writes."""
import hashlib
import json
import os
import pathlib
import stat
from .r46_recovery_inspect import inspect

TRACKS=("MM01","MM02")
def require(ok,reason):
    if not ok: raise ValueError(reason)
def digest(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def canonical(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def private_dir(p):
    require(p.is_absolute() and p.resolve()==p and p.is_dir() and p.stat().st_uid==os.getuid() and stat.S_IMODE(p.stat().st_mode)==0o700,"PRIVATE_DIRECTORY")
def build_index(ledger,manifest,*,control_head,version_head,source_paths):
    require(ledger["state"]=="ACTIVE" and ledger["execution_revision"]["id"]=="V02-R4.7","CONTROLLER")
    pending=ledger["concurrency"]["pending_claims"]
    require(len(pending)==1 and pending[0]["task"]==540 and pending[0]["claim"]=="R47-G1-U05-540-01" and pending[0]["state"]=="CLAIMED" and pending[0]["base"]==version_head,"CLAIM")
    receipts=ledger["integration_receipts"]
    require(receipts[-1]["head"]==version_head and {534,535,537,539}<={x["task"] for x in receipts},"PREDECESSORS")
    require(set(source_paths)==set(TRACKS),"FIXED_BATCH")
    sources={s["id"]:s for s in manifest["sources"]}
    require(set(sources)==set(TRACKS) and len(manifest["sources"])==2,"MANIFEST")
    items=[]
    for sid in TRACKS:
        s=sources[sid];g=ledger["private_experiment_grants"][sid]
        require(g["state"]=="CONSUMED" and g["remaining_candidates"]==0,"CONSUMED_ONLY")
        require(s["rights"]=="OWNER_AUTHORIZED_CONDITIONAL_PRIVATE_RESEARCH_DERIVATIVE" and s["distribution"] is False and s["training"] is False and s["reference_use"] is False and s["candidate_route"]=="E08_LINKED_UNIFORM_GAIN","RIGHTS")
        src=pathlib.Path(source_paths[sid]);dst=pathlib.Path(g["destination"])
        private_dir(src.parent);private_dir(dst)
        require(src.is_file() and not src.is_symlink() and digest(src)==s["sha256"],"SOURCE_HASH")
        q=inspect(ledger,sid,dst);o=g["dispatch"]["outcome"]
        require(q["state"]=="ARCHIVED_ARTIFACT_MATCH" and not q["execution_authority"] and not q["retry_allowed"],"ARCHIVE")
        require(o["source_sha256"]==s["sha256"] and o["clock_id"]==s["clock_id"] and all(o[k]==s[k] for k in ("rate","frames","channels")) and s["original_protected"]==[[0,s["frames"]]],"NATIVE_BINDING")
        require(-s["max_cut_db"]<=o["gain_db"]<=0 and o["output_peak"]<=s["ceiling_db"],"ROUTE_LIMIT")
        items.append(dict(id=sid,state="EXISTING_PRIVATE_CANDIDATE",source_path=str(src),source_sha256=s["sha256"],source_pcm_sha256=s["pcm_sha256"],clock_id=s["clock_id"],rate=s["rate"],frames=s["frames"],channels=s["channels"],candidate_path=str(dst/"candidate.wav"),receipt_path=str(dst/"COMMITTED.json"),candidate_wav_sha256=q["wav_sha256"],candidate_pcm_sha256=q["output_pcm_sha256"],receipt_sha256=q["receipt_sha256"],recipe_sha256=g["recipe_sha256"],terminal_acceptance=q["terminal_acceptance"],run_id=q["run_id"],gain_db=o["gain_db"],peak_before_db=o["input_peak"],peak_after_db=o["output_peak"],lufs_before=o["input_lufs"],lufs_after=o["output_lufs"],original_protected=s["original_protected"],rollback="USE_HASH_VERIFIED_ORIGINAL_NO_INVERSE_RENDER",rights=s["rights"],third_party_license=s["third_party_license"],quality="NOT_ASSESSED",vocal_edit="NOT_QUALIFIED",execution_authority=False))
    return dict(schema="audio-kg.r47.u05.private-index.v1",task=540,claim=pending[0]["claim"],control_head=control_head,version_head=version_head,selected_batch=537,feedback=539,selected_count=2,existing_candidates=2,new_renders=0,items=items,excluded={"MM03_15":"NOT_SELECTED","MM16_20":"ISOLATED","Muse5":"SEPARATE_PENDING_U01"},feedback_disposition={"verified_vocal_intervals":17,"risk_intervals":2,"all_protected":True,"observer":"NO_CHANGE"},formal_adoption=False,distribution=False,training=False,execution_authority=False,retry_allowed=False)
def publish_index(path,index):
    """Exclusive private metadata publication. Existing mismatched file: HOLD, no overwrite."""
    p=pathlib.Path(path);private_dir(p.parent)
    data=canonical(index)
    require(p.name=="u05-batch-540.json","INDEX_NAME")
    if p.exists() or p.is_symlink():
        require(p.is_file() and not p.is_symlink() and p.stat().st_uid==os.getuid() and stat.S_IMODE(p.stat().st_mode)==0o600 and p.read_bytes()==data,"EXISTING_INDEX_MISMATCH")
        return "EXISTING_EXACT_INDEX",hashlib.sha256(data).hexdigest()
    # Stage complete metadata under owner-only parent and atomically link without overwrite.
    import tempfile
    fd,tmp=tempfile.mkstemp(prefix=".u05-index-",dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.link(tmp,p)
        dfd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    finally:
        os.unlink(tmp)
    require(p.read_bytes()==data and stat.S_IMODE(p.stat().st_mode)==0o600,"INDEX_READBACK")
    return "PUBLISHED_PRIVATE_INDEX",hashlib.sha256(data).hexdigest()
