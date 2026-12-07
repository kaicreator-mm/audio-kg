"""K02 actual source-local query, evidence, lineage and playback controls."""
import json,pathlib,sys,tempfile,unittest
import sap
import k02_corpus_consume as k
from source_clock import NativeClock
P=pathlib.Path
w=P(sys.argv[1]);d=w/"s04-retained-254-1f4b2538";root=d/"published"
receipt=d/"delivery-receipt.json"
assert sap.file_sha(receipt)=="19daf25d8d3e199f957dedac97f5da4feb0287033f241dde67c04c87d2a0bdea"
old=w/"t05-execution-7408431366";mf=w/"t05-live-candidate-7f8ca05.private.json"
assert sap.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
assert sap.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
allowed={x["sha256"] for x in sap.read_json(mf)["sources"]};paths={}
for x in sap.read_json(old/"sources/manifest.json")["files"]:
    p=sap.safe(old/"sources",x["file"]);assert x["sha256"] in allowed and sap.file_sha(p)==x["sha256"];paths[x["sha256"]]=p
rows=sap.read_json(receipt)["rows"]
pin=lambda r:{a:r[a] for a in ("source_sha256","build_id","seal_sha256")}
members=[pin(x["successor"]) for x in rows];parents=[pin(x["parent"]) for x in rows]
pins={(x["source_sha256"],x["build_id"],x["seal_sha256"]) for x in members+parents}
auth=lambda s,b,h:(s,b,h) in pins and s in paths
v=k.query(root,members,authorize=auth)
assert v==k.query(root,list(reversed(members)),authorize=auth)
assert sum(map(len,v["records_by_kind"].values()))==83
assert len(v["patterns"])==4 and len(v["actual_contrasts"])==4
assert all(len(x["dimensions"])==11 and len(x["plans"])==4 for x in v["professional"])
assert all(not p["verified_counterexamples"] and p["denominator"]==2 for p in v["patterns"])
lineage=[];renders=[];controls=[]
def refuse(fn,word):
    try:fn()
    except ValueError as e:assert word in str(e),str(e);controls.append(word)
    else:raise AssertionError(word)
for a,p in zip(members,parents):
    m=k.Member(root,a,authorize=auth);lineage.append(m.lineage(p))
    ref=next(ref for x,ref in m.records.values() if x["kind"]=="mix_reference")
    before=sap.file_sha(m.path/"seal.json")
    native=NativeClock(paths[a["source_sha256"]],a["source_sha256"],duration="long-360",keep_pcm=True)
    wav,r=m.render(ref,paths[a["source_sha256"]],native)
    assert r["sample_equal"] and sap.digest(wav)==r["wav_sha256"] and r["source_sha256"]==a["source_sha256"]
    assert before==sap.file_sha(m.path/"seal.json")
    renders.append(r)
    refuse(lambda:m.resolve(dict(ref,artifact_sha256="0"*64)),"exact knowledge reference")
    refuse(lambda:m.lineage(dict(p,seal_sha256="0"*64)),"parent authority")
    x,_=m.records[ref["part_id"]]
    refuse(lambda:m.evidence(dict(x["evidence"][0],artifact_sha256="0"*64)),"artifact identity")
    refuse(lambda:m.evidence(dict(x["evidence"][1],json_pointer="/missing")),"pointer key")
    del native,wav
# Explicit scope/denominator controls; a note observation cannot count as chord coverage.
assert k.scope(("NOTE_LABEL_TRANSITION","vocals",1))!=k.scope(("CHORD_LABEL_TRANSITION","mix","major-minor","C","G"))
assert k.pointer({"a/b":{"~x":[7]}},"/a~1b/~0x/0")==7
refuse(lambda:k.pointer([1],"/01"),"pointer index")
refuse(lambda:k.pointer({"x":1},"/~2"),"pointer escape")
with tempfile.TemporaryDirectory() as t:
    f=P(t)/"query.json";sap.put_json(f,v);assert sap.read_json(f)==k.query(root,members,authorize=auth)
print("K02_QUERY_ACTUAL",json.dumps(dict(source_count=2,records=83,patterns=len(v["patterns"]),typed_observed_denominators=[x["observed_denominator"] for x in v["patterns"]],actual_contrasts=len(v["actual_contrasts"]),dimensions=22,creative_plans=8,lineage=lineage,renders=renders,query_sha256=v["query_sha256"],controls=controls,acceptedClaims=0),sort_keys=True),flush=True)
