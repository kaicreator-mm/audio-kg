"""R2 A03 source-local execution bridge; never provider or canonical import.

The caller binds a trusted plan and existing source permission. Reuse the R1
runner's exact lease, reservation, validation and output digest checks.
"""
import argparse
import json
import os
from pathlib import Path
import v02_durable_job as durable

MANIFEST_SHA="821ee40f1b9ebdb050e9511d6518bc3b4debf93088a17405dfbca3aecaabbe52"
ACOUSTICS_RECEIPT_SHA="a9f8496c165659c2138d2fd8c88d51fff30bf7701255e8ded90a2c1fb199a4a2"

def retained_context(p):
    # Existing B02 implementation, actual retained private inputs only.
    from v02_r2_knowledge_context import pilot_context
    q=p/"result-review-01/local-evaluation-v1"
    return pilot_context((p/"01_EVIDENCE.json").read_bytes(),(p/"05_INPUT_MANIFEST.json").read_bytes(),
        expected_manifest_sha256=MANIFEST_SHA,
        acoustics_raw=(q/"06_MEASURED_ACOUSTICS.json").read_bytes(),
        acoustics_receipt_raw=(q/"evaluation-receipt.json").read_bytes(),
        expected_acoustics_receipt_sha256=ACOUSTICS_RECEIPT_SHA)

def context_bytes(payload):
    # Bind the B02 canonical UTF8 bytes, not the runner's ASCII serialization.
    from v02_r2_knowledge_context import canonical
    return canonical(payload)

def worker(p,verify=False):
    folder=Path(os.environ["AUDIO_KG_ATTEMPT_DIR"])
    output=folder/"context.json"
    payload=retained_context(p)
    raw=context_bytes(payload)
    durable.need(len(raw)<=24576,"context byte budget")
    if verify:
        durable.need(output.is_file() and not output.is_symlink() and output.read_bytes()==raw,
                     "context replay drift")
    else:
        # Publish a complete file atomically. Only the runner holds this stage.
        tmp=folder/".context.tmp"
        with tmp.open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,output);durable.syncdir(folder)

def import_context(root,pin,step):
    """Import a verified completed context into a private immutable staging receipt.
    The same plan/step/artifact returns the same record; never rewrites a receipt.
    This is not a SAP claim, a release, or a provider attempt reservation.
    """
    root=Path(root)
    z=durable.load(root,pin)
    with durable.lease(root):
        _,rows=durable.history(root,pin,z)
        durable.need(step in rows and rows[step],"missing step")
        folder,term=rows[step][-1]
        durable.need(term is not None and term["state"]=="DONE","not completed")
        durable.need(set(term["artifacts"])=={"context.json"},"unexpected context artifacts")
        item=term["artifacts"]["context.json"]
        raw=(folder/"outputs/context.json").read_bytes()
        durable.need(len(raw)==item["bytes"] and durable.sha(raw)==item["sha256"] and len(raw)<=24576,"context artifact drift")
        payload=json.loads(raw)
        spec=next(s for s in z["steps"] if s["id"]==step)
        durable.need(isinstance(payload,dict) and payload.get("source_sha256")==spec["source_sha256"],"context source binding")
        durable.need(context_bytes(payload)==raw and payload.get("format")=="audio-kg-v02-r2-advisory-context/1"
                     and payload.get("scope")=="REVIEW_GUIDANCE_ONLY_NOT_SONG_TRUTH"
                     and type(payload.get("acceptedClaims")) is int and payload["acceptedClaims"]==0 and payload.get("dispatch_authorized") is False,
                     "context advisory scope")
        rid=durable.sha(durable.canonical([pin,step,item["sha256"]]))
        record={"format":"audio-kg-v02-r2-private-context-import/1","receipt_id":rid,
                "plan_sha256":pin,"admission_sha256":z["admission_sha256"],"step":step,
                "artifact_sha256":item["sha256"],"artifact_bytes":item["bytes"],
                "terminal_sha256":durable.sha(durable.canonical(term)),
                "payload":payload,"canonical_import":False,"acceptedClaims":0,"dispatch_authorized":False}
        dest=root/"imports"
        if not dest.exists():dest.mkdir(mode=0o700);durable.syncdir(root)
        durable.private(dest)
        p=dest/(rid+".json")
        if p.exists():
            durable.need(durable.read(p)==record and p.read_bytes()==durable.canonical(record),"immutable import drift")
        else:
            durable.atomic(p,record)
            durable.need(durable.read(p)==record,"import readback drift")
        return record

def main():
    a=argparse.ArgumentParser()
    a.add_argument("action",choices=("build","verify","import"))
    a.add_argument("path",type=Path);a.add_argument("pin",nargs="?");a.add_argument("step",nargs="?")
    x=a.parse_args()
    if x.action=="import":
        record=import_context(x.path,x.pin,x.step)
        print(json.dumps({k:v for k,v in record.items() if k!="payload"},sort_keys=True))
    else:
        worker(x.path,x.action=="verify")
if __name__=="__main__":main()
