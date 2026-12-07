import json,sys,tempfile,pathlib
import sap
import k02_corpus_view as k
P=pathlib.Path
w=P(sys.argv[1]);d=w/"s04-retained-254-1f4b2538"
receipt=d/"delivery-receipt.json"
assert sap.file_sha(receipt)=="19daf25d8d3e199f957dedac97f5da4feb0287033f241dde67c04c87d2a0bdea"
old=w/"t05-execution-7408431366"
assert sap.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895"
mf=w/"t05-live-candidate-7f8ca05.private.json"
assert sap.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5"
allowed={x["sha256"] for x in sap.read_json(mf)["sources"]}
for x in sap.read_json(old/"sources/manifest.json")["files"]:
    assert x["sha256"] in allowed and sap.file_sha(sap.safe(old/"sources",x["file"]))==x["sha256"]
rows=sap.read_json(receipt)["rows"]
members=[{a:x["successor"][a] for a in ("source_sha256","build_id","seal_sha256")} for x in rows]
pins={(x["source_sha256"],x["build_id"],x["seal_sha256"]) for x in members}
auth=lambda s,b,h:(s,b,h) in pins and s in allowed
root=d/"published"
v=k.build_view(root,members,authorize=auth)
assert v["source_count"]==2 and sum(x["knowledge_records"] for x in v["members"])==83
assert v==k.build_view(root,list(reversed(members)),authorize=auth)
with tempfile.TemporaryDirectory() as tmp:
    f=P(tmp)/"view.json";sap.put_json(f,v);assert k.readback(root,sap.read_json(f),authorize=auth)==v
def refuse(fn,word):
    try:fn()
    except ValueError as e:assert word in str(e),str(e)
    else:raise AssertionError(word)
refuse(lambda:k.build_view(root,[members[0],members[0]],authorize=auth),"duplicate source")
refuse(lambda:k.build_view(root,members,authorize=lambda *a:False),"authority")
bad=[dict(members[0],seal_sha256="0"*64),members[1]]
refuse(lambda:k.build_view(root,bad,authorize=lambda *a:True),"seal anchor")
refuse(lambda:k.readback(root,dict(v,source_count=3),authorize=auth),"view drift")
print("K02_ACTUAL",json.dumps(dict(source_count=v["source_count"],knowledge_records=sum(x["knowledge_records"] for x in v["members"]),patterns=len(v["patterns"]),observed_kinds=len(v["observed_kind_sources"]),view_sha256=v["view_sha256"],controls=["reverse_order","persisted_readback","duplicate_source","denied_authority","wrong_seal","tampered_view"],acceptedClaims=0),sort_keys=True))
