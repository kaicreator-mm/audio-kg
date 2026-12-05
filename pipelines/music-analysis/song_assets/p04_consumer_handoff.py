"""P04 materialized partial asset handoff to R04/P08, no second index."""
import json
import sap_v2_contract as c
import scoped_delivery as delivery
from pipeline_v2_qualification import pinned_object
from pipeline_v2_acoustic_asset import check
from mix_event_delivery import events

digest=delivery.a.digest
def make(bundle,anchor,meta,meta_sha,npz,event,event_sha,extra_binding,binding_sha,schema,*,authorize):
    blobs=delivery.verify(bundle,anchor,authorize=authorize)
    r=json.loads(blobs["receipt"]);b=pinned_object(extra_binding,binding_sha)
    c.need(r["stage"]=="mix_cpu" and b["format"]=="audio-kg-scoped-module-binding/1" and
           b["scope"]=="ADAPTATION_EVALUATION_ONLY" and b["acceptedClaims"]==0 and
           {(m["capability"],m["implementation"]) for m in b["modules"]}==
           {("CAP-P03-WAVEFORM@1","IMPL-P03-WAVEFORM@1"),("CAP-P04-ACOUSTIC-FRAMES@1","IMPL-P04-ACOUSTIC-FRAMES@1")},"P04 acoustic implementation lineage")
    m=check(npz,meta,meta_sha,bundle,anchor,authorize=authorize)
    e=pinned_object(event,event_sha)
    c.need(events(bundle,anchor,schema,authorize=authorize)==event,"P04 event exact derivation")
    arts=[dict(id="acoustic",path=m["path"],sha256=m["sha256"],bytes=m["bytes"],component=c.ROLES["acoustic"][0])]
    roles={"acoustic":dict(status="PARTIAL",reason="bounded native acoustic interval; not complete song",artifact_id="acoustic",witness_sha256=meta_sha)}
    files={m["path"]:npz}
    for role,v in e["events"].items():
        raw=v["jsonl_utf8"].encode();c.need(digest(raw)==v["sha256"] and v["path"] in c.ROLES[role][2],"P04 event artifact bytes")
        files[v["path"]]=raw
        arts.append(dict(id=role,path=v["path"],sha256=v["sha256"],bytes=len(raw),component=c.ROLES[role][0]))
        roles[role]=dict(status="PARTIAL",reason="candidate observations or abstentions; no independent labels",artifact_id=role,witness_sha256=event_sha)
    result=c.canonical(dict(format="audio-kg-p04-consumer-handoff/1",delivery_sha256=anchor,source_sha256=r["source_sha256"],
         clock=r["clock"],interval=r["interval"],acoustic_binding_sha256=binding_sha,acoustic_metadata_sha256=meta_sha,
         event_delivery_sha256=event_sha,artifacts=arts,roles=roles,status="PARTIAL",
         disposition="REUSE_SHARED_CQT_AND_NATIVE_ACOUSTIC_LIMITED",production_eligible=False,acceptedClaims=0))
    return result,files
