"""K02 actual source-local query, evidence, lineage and playback controls."""
import json,pathlib,sys,tempfile,unittest
import sap
import k02_corpus_consume as k
import k02_library as lib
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

# Representative actual library queries: all proposals are blocked, no inferred cover edges.
library=lib.library(root,members,authorize=auth)
assert len(library["creative_patterns"])==4 and all(len(p["supporting_sources"])==2 and p["execution_state"]=="BLOCKED_UNQUALIFIED" for p in library["creative_patterns"])
assert len(library["coverage_contrasts"])==2 and all(sorted(x["valid_windows"] for x in p["rows"])==[0,6] for p in library["coverage_contrasts"])
assert library["work_edges"]==[] and library["work_family_scope"]=="NOT_ASSESSED"
assert library==lib.library(root,list(reversed(members)),authorize=auth)
# Every proposed plan/finding and contrast resolves to exact retained K01 evidence.
for p in library["creative_patterns"]:
    for ref in p["evidence"]:
        m=k.Member(root,ref["member"],authorize=auth)
        for ident in [ref["record_id"]]+ref["finding_record_ids"]:m.resolve(m.records[ident][1])
        assert k.pointer(json.loads(m.bytes("k01-professional")),ref["pointer"])["record_id"]==ref["record_id"]
for p in library["coverage_contrasts"]:
    for x in p["rows"]:
        ref=x["ref"];a={key:ref[key] for key in ("source_sha256","build_id","seal_sha256")}
        m=k.Member(root,a,authorize=auth);r0,_=m.resolve(ref);assert r0["value"]["valid_windows"]==x["valid_windows"]
# Verify explicit version replacement: parent membership yields no historical proposals.
parent_view=lib.library(root,parents,authorize=auth)
assert parent_view["creative_patterns"]==[] and parent_view["library_sha256"]!=library["library_sha256"]
refuse(lambda:lib.library(root,[members[0],parents[0]],authorize=auth),"duplicate source")
refuse(lambda:lib.readback(root,members,dict(library,acceptedClaims=1),authorize=auth),"library drift")
dest=P(sys.argv[2]);assert dest.parent.resolve()==w.resolve() and not dest.exists()
import os
with tempfile.TemporaryDirectory(prefix=".k02-stage-",dir=w) as td:
    stage=P(td)/"delivery";stage.mkdir(mode=0o700)
    for name,body in (("library.json",library),("query.json",v)):
        f=stage/name;f.write_bytes(sap.canonical(body));f.chmod(0o600)
        with f.open("rb") as h:os.fsync(h.fileno())
    fd=os.open(stage,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    os.rename(stage,dest);fd=os.open(w,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
assert lib.readback(root,members,sap.read_json(dest/"library.json"),authorize=auth)==library
print("K02_LIBRARY_ACTUAL",json.dumps(dict(library_sha256=library["library_sha256"],retained_sha256=sap.file_sha(dest/"library.json"),query_file_sha256=sap.file_sha(dest/"query.json"),creative_patterns=[dict(kind=p["kind"],target_language=p["target_language"],support=len(p["supporting_sources"]),denominator=p["denominator"]) for p in library["creative_patterns"]],coverage_contrasts=[dict(kind=p["kind"],observed_denominator=p["observed_denominator"],valid_windows=[x["valid_windows"] for x in p["rows"]],windows=8) for p in library["coverage_contrasts"]],work_edges=0,parent_creative_patterns=0,source_count=2,acceptedClaims=0),sort_keys=True),flush=True)
