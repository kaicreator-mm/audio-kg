"""P03 consumer handoff. ASR is not a required technical phase unless selected.
A scoped observation does not qualify individual stem acoustic truth.
"""
import json,pathlib
import sap_v2_contract as c
import scoped_delivery as delivery
from pipeline_v2_qualification import pinned_object
import retained_separation as retained

digest=delivery.a.digest
def make(root,bundle,anchor,alignment,alignment_sha,extra_binding,binding_sha,track,*,authorize,authorize_receipts):
    blobs=delivery.verify(bundle,anchor,authorize=authorize)
    o=json.loads(blobs["observation"]);r=json.loads(blobs["receipt"])
    d=pinned_object(alignment,alignment_sha);b=pinned_object(extra_binding,binding_sha)
    c.need(r["stage"]=="demucs" and d["format"]=="audio-kg-scoped-alignment-observation/1" and
           d["source_sha256"]==r["source_sha256"] and d["clock"]==r["clock"] and d["delivery_sha256"]==anchor and
           d["acceptedClaims"]==0 and d["asr_phase"]=="NOT_SELECTED","P03 alignment lineage")
    c.need(b["format"]=="audio-kg-scoped-module-binding/1" and b["scope"]=="ADAPTATION_EVALUATION_ONLY" and
           b["acceptedClaims"]==0 and len(b["modules"])==1 and
           (b["modules"][0]["capability"],b["modules"][0]["implementation"])==("CAP-P03-ALIGNMENT@1","IMPL-P03-ALIGNMENT@1"),"P03 alignment implementation")
    diag=d["diagnostic"];clock=r["clock"];N=clock["frame_count"]
    c.need(diag["input_pcm_equal"] is True and diag["qualification"]=="UNQUALIFIED" and
           diag["input_frames"]==N==diag["expected_input_frames"] and diag["input_rate_hz"]==clock["sample_rate_hz"] and
           diag["input_channels"]==clock["source_channels"] and set(diag["stem_geometry"])==set(o["stem_assets"]) and
           all(g==dict(frames=N,rate_hz=clock["sample_rate_hz"],channels=clock["source_channels"]) for g in diag["stem_geometry"].values()),"P03 native alignment diagnostics")
    c.need(bool(diag["windows"]) and all(v["peak_lag_frames"]==0 for v in diag["windows"]),"P03 sampled reconstruction delay")
    root=pathlib.Path(root)
    retained.verify(root,o["demucs_receipts"],authorize=authorize_receipts)
    def load(phase,key,pin):
        f=retained._file(root,"phase-"+phase+"/"+key+".json")
        c.need(retained.sha(f)==pin,"P03 phase drift")
        return json.loads(f.read_bytes())
    p=o["prepare_receipts"];q=o["demucs_receipts"]
    pre=load("prepare","request",p["request"]);pr=load("prepare","child-result",p["child-result"])
    sep=load("demucs","request",q["request"]);sr=load("demucs","child-result",q["child-result"])
    c.need(pre["inputs"][track]["source"]["sha256"]==r["source_sha256"] and pr["request_sha256"]==p["request"] and
           pr["outputs"]==sep["inputs"] and sep["inputs"][track]["separation_input"]["sha256"]==d["mix_sha256"] and
           sr["outputs"][track]==o["stem_assets"] and d["stem_sha256"]=={k:v["sha256"] for k,v in o["stem_assets"].items()},"P03 selected technical phase linkage")
    # Explicitly resolve only the selected technical phases. This is a
    # source-clock receipt, not a general ALIGNED_FULL or model-quality grant.
    mapping=c.canonical(dict(source_sha256=r["source_sha256"],clock=clock,alignment_sha256=alignment_sha,
                      scope="SAMPLED_RECONSTRUCTION_AND_NATIVE_GEOMETRY_ONLY"))
    phase={"prepare":digest(c.canonical(p)),"demucs":digest(c.canonical(q))}
    core=dict(source_sha256=r["source_sha256"],clock=clock,phases=phase,mapping_sha256=digest(mapping))
    technical=dict(core,receipt_sha256=digest(c.canonical(core)))
    c.technical_alignment(technical,r["source_sha256"],clock,{"prepare","demucs"},lambda v:v==technical)
    return c.canonical(dict(format="audio-kg-p03-consumer-handoff/1",delivery_sha256=anchor,
         source_sha256=r["source_sha256"],clock=clock,alignment_sha256=alignment_sha,
         alignment_binding_sha256=binding_sha,technical_alignment=technical,technical_mapping=json.loads(mapping),
         selected_asr="NOT_SELECTED",roles=json.loads(blobs["handoff"])["roles"],status="PARTIAL",
         disposition="REUSE_RETAINED_FOUR_STEM_LIMITED",production_eligible=False,acceptedClaims=0))
