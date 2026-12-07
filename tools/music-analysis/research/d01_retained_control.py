"""Actual D01 private source-local candidate generation and exclusion control."""
import json,pathlib,sys,tempfile
import sap
import d01_task_manifests as d
from source_clock import NativeClock
import s03_interval_assets as intervals
P=pathlib.Path
w=P(sys.argv[1]);r=w/"s04-retained-254-1f4b2538";root=r/"published"
assert sap.file_sha(r/"delivery-receipt.json")=="19daf25d8d3e199f957dedac97f5da4feb0287033f241dde67c04c87d2a0bdea"
old=w/"t05-execution-7408431366";mf=w/"t05-live-candidate-7f8ca05.private.json"
assert sap.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
assert sap.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
allowed={x["sha256"] for x in sap.read_json(mf)["sources"]};paths={}
for x in sap.read_json(old/"sources/manifest.json")["files"]:
    p=sap.safe(old/"sources",x["file"]);assert x["sha256"] in allowed and sap.file_sha(p)==x["sha256"];paths[x["sha256"]]=p
rows=sap.read_json(r/"delivery-receipt.json")["rows"]
members=[{k:x["successor"][k] for k in ("source_sha256","build_id","seal_sha256")} for x in rows]
pins={(x["source_sha256"],x["build_id"],x["seal_sha256"]) for x in members}
auth=lambda s,b,h:(s,b,h) in pins and s in paths
kw=dict(purpose="TRAINING",authorize=auth,resolve_group=lambda s:dict(source_sha256=s,work_family=None,receipt_sha256=None),resolve_label=lambda _:None,resolve_rights=lambda _:None)
v=d.build(root,members,**kw)
assert len(v["candidates"])==56 and {x["task"] for x in v["missing"]}=={"LYRIC_ASR"} and not v["eligible"] and len(v["excluded"])==len(v["candidates"])
assert d.build(root,list(reversed(members)),**kw)==v
with tempfile.TemporaryDirectory() as t:
    p=P(t)/"candidate.json";sap.put_json(p,v);assert d.readback(root,members,sap.read_json(p),**kw)==v
# Attempted promotion with constructed receipt shapes cannot override package UNKNOWN.
fake=dict(kw,resolve_group=lambda s:dict(source_sha256=s,work_family="fixture-"+s,receipt_sha256="a"*64),resolve_label=lambda x:dict(candidate_id=x["id"],source_sha256=x["member"]["source_sha256"],purpose=x["purpose"],state="INDEPENDENT_VERIFIED",receipt_sha256="b"*64),resolve_rights=lambda x:dict(candidate_id=x["id"],source_sha256=x["member"]["source_sha256"],purpose=x["purpose"],source_permission="ALLOWED",label_permission="ALLOWED",receipt_sha256="c"*64))
z=d.build(root,members,**fake);assert not z["eligible"] and all(x["reasons"]==["PACKAGE_PURPOSE_RIGHTS_NOT_ALLOWED"] for x in z["excluded"])
def refuse(fn,word):
    try:fn()
    except ValueError as e:assert word in str(e),str(e)
    else:raise AssertionError(word)
refuse(lambda:d.build(root,[members[0],members[0]],**kw),"duplicate source")
refuse(lambda:d.build(root,members,**dict(kw,authorize=lambda *a:False)),"authority")
refuse(lambda:d.readback(root,members,dict(v,source_count=3),**kw),"manifest drift")
renders=[]
for m in members:
    s=m["source_sha256"];pkg=root/s/m["build_id"]
    item=next(x for x in v["candidates"] if x["member"]==m and x["task"]=="AUDIO_SEGMENT")
    raw=(pkg/"evidence/s03-relations.json").read_bytes()
    native=NativeClock(paths[s],s,duration="long-360",keep_pcm=True)
    assert native.receipt==sap.read_json(pkg/"evidence/build-plan.json")["input_pins"]["native_clock"]
    wav,receipt=intervals.render(raw,sap.digest(raw),item["part_id"],paths[s],native,authorize=lambda b,i:b==raw and i==item["part_id"] and auth(s,m["build_id"],m["seal_sha256"]))
    assert receipt["sample_equal"] and receipt["interval"]==item["interval"] and sap.digest(wav)==receipt["wav_sha256"]
    renders.append(receipt);del native,wav
from collections import Counter
print("D01_ACTUAL",json.dumps(dict(sources=2,candidates=len(v["candidates"]),eligible=len(v["eligible"]),excluded=len(v["excluded"]),by_task=dict(Counter(x["task"] for x in v["candidates"])),missing=dict(Counter(x["task"] for x in v["missing"])),manifest_sha256=v["manifest_sha256"],renders=renders,controls=["reverse_order","persisted_readback","constructed_rights_not_override","duplicate_source","denied_authority","tampered_manifest"],acceptedClaims=0),sort_keys=True),flush=True)
