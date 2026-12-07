"""P09 fresh GPU stem handoff -> existing bounded P05 candidate features.
No new DSP, model, scheduler or publication. Current authority and exact
GPU terminal / source scope are provided by the owning controller.
"""
import json,hashlib,pathlib
import sap_v2_contract as c
import pipeline_v2_stem_assets as stems
from song_assets import p05_feature_payload as payload,p05_sap_projection as projection
from music_algorithms import local_voicing
P=pathlib.Path
ROOT=P(__file__).resolve().parents[3]
LEGACY="0a906e28cccf51a3b94f5b7ddb42e269a10effb2bbe8638c67f048bc0379398b"
CANDIDATE="3bc7d833dcadaaa38be42b1aaf2f5f77d4b2c27283148c5c69df899bbd872965"
NEGATIVE="69e87325df369984448ca0bbc3548f1365ce8b9d04764cd356bb0ce45df7118d"
def sha(x):return hashlib.sha256(x).hexdigest()
def bound(raw,h,read_evidence):
    c.need(sha(raw)==h,"P09 P05 binding pin")
    z=json.loads(raw)
    c.need(z["format"]=="audio-kg-scoped-module-binding/1" and z["scope"]=="ADAPTATION_EVALUATION_ONLY" and z["acceptedClaims"]==0,"P09 P05 binding scope")
    for m in z["modules"]:
        for a in m["assets"]:
            p=ROOT/a["path"]
            c.need(p.resolve().is_relative_to(ROOT) and p.is_file(),"P09 P05 asset path")
            data=p.read_bytes();c.need(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==a["blob"],"P09 P05 algorithm drift")
        for e in m["evaluations"]:
            v=read_evidence(e["receipt_sha256"]);c.need(isinstance(v,bytes) and sha(v)==e["receipt_sha256"] and e["result"]=="LIMITED","P09 P05 evidence pin")
    return z

def analyze(root,receipt,anchor,manifest,terminal,legacy,candidate,schema,start,end,*,authorize,read_evidence):
    root=P(root);c.need(c.pin(anchor) and sha(receipt)==anchor,"P09 GPU delivery pin")
    z=json.loads(receipt);t=json.loads(terminal);m=json.loads(manifest)
    c.need(z["format"]=="audio-kg-p09-real-demucs-result/1" and z["acceptedClaims"]==0 and z["asr_calls"]==z["provider_calls"]==0 and z["stem_count"]==4 and z["terminal_sha256"]==sha(terminal) and t["state"]=="DONE" and sha(manifest)==z["asset_sha256"],"P09 GPU terminal/manifest binding")
    c.need(m["source_sha256"]==z["source_sha256"] and m["clock"]==z["clock"] and {k:v["sha256"] for k,v in m["assets"].items()}==z["stem_sha256"],"P09 GPU source-local stem identity")
    clock=z["clock"];r=clock["sample_rate_hz"];c.bounds(start,end,clock)
    c.need(end is not None and 1<=(end-start)//r<=8 and (end-start)%r==0,"P09 P05 complete seconds")
    c.need(callable(authorize) and authorize(anchor,z,t,[start,end]) is True,"P09 P05 current authority")
    bound(legacy,LEGACY,read_evidence);bound(candidate,CANDIDATE,read_evidence)
    ne=read_evidence(NEGATIVE);c.need(isinstance(ne,bytes) and sha(ne)==NEGATIVE,"P09 P05 negative evidence")
    recipe=c.canonical(dict(format="audio-kg-p09-fresh-stem-feature-recipe/1",gpu_delivery_sha256=anchor,gpu_terminal_sha256=sha(terminal),
        source_sha256=z["source_sha256"],clock=clock,interval=[start,end],manifest_sha256=sha(manifest),legacy_binding_sha256=LEGACY,
        candidate_binding_sha256=CANDIDATE,negative_evidence_sha256=NEGATIVE,schema_sha256=sha(schema),voicing_policy=local_voicing.POLICY,
        mapping="NATIVE_GEOMETRY_ONLY",acceptedClaims=0))
    tracks={};reads={}
    for role in stems.ROLES:
        tracks[role],reads[role]=stems.read_region(manifest,z["asset_sha256"],root,role,start,end,
            authorize=lambda h,o,k,a,b:h==z["asset_sha256"] and o==m and k==role and (a,b)==(start,end) and authorize(anchor,z,t,[start,end]) is True)
    raw,arrays=payload.build(tracks,r,start,end,minimum_rms=1/32768,voicing_policy=local_voicing.POLICY)
    ph=sha(raw)
    assets,events=projection.project(raw,arrays,payload_sha=ph,source_sha=z["source_sha256"],clock=clock,provenance_id="p05-candidate",record_schema=json.loads(schema),
        authorize=lambda s,p,t,v:s==z["source_sha256"] and p==ph and t==clock and v==[start,end] and authorize(anchor,z,json.loads(terminal),v) is True)
    result=dict(format="audio-kg-p09-fresh-stem-feature-result/1",source_sha256=z["source_sha256"],clock=clock,interval=[start,end],
        gpu_delivery_sha256=anchor,gpu_terminal_sha256=sha(terminal),recipe_sha256=sha(recipe),manifest_sha256=sha(manifest),reads=reads,payload_sha256=ph,
        artifacts={k:dict(sha256=sha(v),bytes=len(v)) for k,v in assets.items()},counts={k:len(v) for k,v in events.items()},status="PARTIAL",
        reference_quality="NOT_ASSESSED",singer_asset="NOT_QUALIFIED",acceptedClaims=0)
    return result,recipe,assets
