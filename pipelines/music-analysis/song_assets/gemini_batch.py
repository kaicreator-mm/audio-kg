"""Small local batch boundary for Gemini Drive assisted semantic tasks.

The caller supplies exact package paths/seals, the trusted manifest pin, and
the downloaded return directory. No Drive credentials, model calls, native
inference, publication, or new catalog. Keep per-track outcomes independent.
"""
from pathlib import Path
import re
import sap
import gemini_drive

MAX_TRACKS=6
MAX_TASK_BYTES=98304
MAX_MANIFEST_BYTES=16384
ALIAS=re.compile(r"[A-Z][0-9]{2}")
BATCH=re.compile(r"[a-z0-9][a-z0-9-]{0,63}")

def _selection(sources):
    sap.need(isinstance(sources,dict) and 1<=len(sources)<=MAX_TRACKS,"batch size")
    seen=set()
    for alias,(package,seal) in sources.items():
        p=Path(package)
        sap.need(isinstance(alias,str) and ALIAS.fullmatch(alias) and sap.pin(seal)
                 and sap.pin(p.name) and sap.pin(p.parent.name),"batch source identity")
        sap.need(p.parent.name not in seen,"duplicate content in batch")
        seen.add(p.parent.name)
    return sources

def prepare_batch(destination,batch,sources,contract,guide_path):
    """Create a fresh local batch from explicitly selected immutable packages.

    Each selected source must already have a usable evidence brief. A failed
    preparation leaves the partial directory for diagnosis, not a ready
    manifest. No existing task or response is overwritten.
    """
    _selection(sources)
    sap.need(isinstance(batch,str) and BATCH.fullmatch(batch),"batch name")
    root=Path(destination);guide=Path(guide_path)
    sap.need(guide.is_file() and not guide.is_symlink() and 0<guide.stat().st_size<=8192,"task guide")
    root.mkdir(mode=0o700)
    (root/"inputs").mkdir(mode=0o700);(root/"results").mkdir(mode=0o700)
    with (root/"TASK.md").open("xb") as f:f.write(guide.read_bytes())
    rows=[]
    for alias,(package,seal) in sources.items():
        p=Path(package);task=root/"inputs"/(alias+".task.json")
        pin=gemini_drive.prepare(p,seal,task,contract,batch+"-"+alias,knowledge=True)
        obj=sap.read_json(task)
        sap.need(task.stat().st_size<=MAX_TASK_BYTES and obj["build_id"]==p.name and
                 obj["request"]["evidence"]["content_sha256"]==p.parent.name,"prepared task binding")
        rows.append({"song":alias,"task":"inputs/"+task.name,"task_sha256":pin,
                     "return":"results/"+alias+".json","build":p.name,"seal":seal,
                     "task_bytes":task.stat().st_size,"context_bytes":len(sap.canonical(obj["knowledge_context"])),
                     "context_sha256":obj["profile"]["knowledge_context_sha256"]})
    m={"format":"sap-gemini-drive-batch/1","batch":batch,"scope":gemini_drive.SCOPE,
       "status":"AWAITING_GEMINI_RETURN","rows":rows,"acceptedClaims":0,
       "task_guide_sha256":sap.file_sha(root/"TASK.md"),
       "purpose":"KG_GUIDED_SONG_REVIEW_AND_ADAPTATION"}
    sap.put_json(root/"manifest.json",m)
    return sap.file_sha(root/"manifest.json")

def validate_batch(batch_root,expected_manifest_sha,sources,results_root,contract):
    """Validate real returned files, preserving successful siblings.

    Manifest/task drift is a batch-level error. Missing or invalid responses
    are per-track outcomes; no automatic retry, rebind, or overwrite.
    This report is structural/source qualification only.
    """
    _selection(sources)
    root=Path(batch_root);results=Path(results_root)
    sap.need(root.is_dir() and not root.is_symlink() and results.is_dir() and not results.is_symlink(),"batch directories")
    mp=sap.safe(root,"manifest.json")
    sap.need(sap.pin(expected_manifest_sha) and 0<mp.stat().st_size<=MAX_MANIFEST_BYTES
             and sap.file_sha(mp)==expected_manifest_sha,"batch manifest pin")
    m=sap.read_json(mp)
    sap.need(m["format"]=="sap-gemini-drive-batch/1" and m["scope"]==gemini_drive.SCOPE
             and m["status"]=="AWAITING_GEMINI_RETURN" and m["acceptedClaims"]==0
             and BATCH.fullmatch(m["batch"]),"batch manifest")
    if "task_guide_sha256" in m:
        sap.need(sap.file_sha(sap.safe(root,"TASK.md"))==m["task_guide_sha256"],"task guide drift")
    rows=m["rows"]
    sap.need(isinstance(rows,list) and len(rows)==len(sources) and
             len({r["song"] for r in rows})==len(rows) and set(r["song"] for r in rows)==set(sources),"exact batch rows")
    # Check all inputs before processing any response.
    for r in rows:
        n=r["song"];p,seal=sources[n];p=Path(p)
        sap.need(r["build"]==p.name and r["seal"]==seal and
                 r["task"]=="inputs/"+n+".task.json" and r["return"]=="results/"+n+".json","batch row binding")
        tp=sap.safe(root,r["task"])
        sap.need(sap.pin(r["task_sha256"]) and 0<tp.stat().st_size<=MAX_TASK_BYTES and
                 sap.file_sha(tp)==r["task_sha256"],"batch task pin")
        task=sap.read_json(tp)
        sap.need(task["build_id"]==p.name and task["seal_sha256"]==seal and
                 task["request"]["evidence"]["content_sha256"]==p.parent.name,"batch task source")
    out=[]
    for r in rows:
        n=r["song"];p,seal=sources[n];rp=results/(n+".json")
        q={"song":n,"build":r["build"],"seal":seal,"task_sha256":r["task_sha256"]}
        # Source drift is fatal, not an invalid Gemini answer.
        sap.need(sap.verify(Path(p),expected_seal=seal)==r["build"],"batch source seal")
        if not rp.exists() and not rp.is_symlink():
            q["status"]="MISSING"
        else:
            try:
                pair,receipt=gemini_drive.validate_return(p,seal,sap.safe(root,r["task"]),r["task_sha256"],rp,contract)
                q.update(status="VALIDATED_CANDIDATE",receipt=receipt,
                         findings=len(pair["review"]["findings"]),plans=len(pair["adaptation"]["plans"]))
            except (ValueError,OSError,KeyError,TypeError,AttributeError) as ex:
                q.update(status="REJECTED",error_type=type(ex).__name__)
        out.append(q)
    counts={k:sum(x["status"]==k for x in out) for k in ("VALIDATED_CANDIDATE","MISSING","REJECTED")}
    return {"format":"sap-gemini-drive-batch-return/1","batch":m["batch"],"manifest_sha256":expected_manifest_sha,
            "scope":gemini_drive.SCOPE,"rows":out,"counts":counts,
            "formal_provider_run":False,"acceptedClaims":0}
