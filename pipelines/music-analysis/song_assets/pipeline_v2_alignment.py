"""Scoped alignment diagnosis on actual retained source/receipt/role bytes."""
import json,pathlib
import sap_v2_contract as c
import scoped_delivery as delivery
import retained_separation as retained
from source_clock import NativeClock
from alignment import diagnose

def observe(root,path,raw,anchor,track,*,authorize,authorize_receipts):
    root=pathlib.Path(root);path=pathlib.Path(path)
    blobs=delivery.verify(raw,anchor,authorize=authorize)
    o=json.loads(blobs["observation"]);r=json.loads(blobs["receipt"])
    c.need(r["stage"]=="demucs" and retained.sha(path)==o["source_sha256"],"alignment source")
    retained.verify(root,o["demucs_receipts"],authorize=authorize_receipts)
    reqpath=retained._file(root,"phase-demucs/request.json")
    c.need(retained.sha(reqpath)==o["demucs_receipts"]["request"],"alignment request drift")
    req=json.loads(reqpath.read_bytes())
    mix=req["inputs"][track]["separation_input"]
    inp=retained._file(root,mix["path"])
    c.need(retained.sha(inp)==mix["sha256"],"alignment mix drift")
    outpath=retained._file(root,"phase-demucs/child-result.json")
    c.need(retained.sha(outpath)==o["demucs_receipts"]["child-result"],"alignment output drift")
    out=json.loads(outpath.read_bytes())["outputs"][track]
    c.need(out==o["stem_assets"],"alignment stem linkage")
    # Verify the selected historical input really belongs to this source.
    pp=retained._file(root,"phase-prepare/request.json")
    c.need(retained.sha(pp)==o["prepare_receipts"]["request"],"alignment prepare drift")
    c.need(json.loads(pp.read_bytes())["inputs"][track]["source"]["sha256"]==o["source_sha256"],"alignment track source")
    stems={k:retained._file(root,v["path"]) for k,v in out.items()}
    clock=NativeClock(path,o["source_sha256"],duration="long-360")
    c.need(all(clock.timeline[k]==v for k,v in o["clock"].items()),"alignment clock")
    diag=diagnose(clock,path,inp,stems)
    c.need(retained.sha(inp)==mix["sha256"] and all(retained.sha(stems[k])==v["sha256"] for k,v in out.items()),"alignment artifact drift")
    return c.canonical(dict(format="audio-kg-scoped-alignment-observation/1",source_sha256=o["source_sha256"],clock=o["clock"],
         delivery_sha256=anchor,mix_sha256=mix["sha256"],stem_sha256={k:v["sha256"] for k,v in out.items()},
         diagnostic=diag,asr_phase="NOT_SELECTED",status="PARTIAL",acceptedClaims=0))
