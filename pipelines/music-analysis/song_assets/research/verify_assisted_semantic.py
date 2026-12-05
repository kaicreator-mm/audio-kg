"""Real successor consumer readback; no semantic provider call."""
import json,pathlib,tempfile,shutil,sys
import sap
from assisted_semantic import read_candidates,SCOPE
root,aux,contract,out=map(pathlib.Path,sys.argv[1:5]);pin=sys.argv[5]
rows=[]
for r in sap.read_json(aux/"receipt.private.json")["rows"]:
    p=next(x for x in root.glob("*/*") if x.name==r["build"])
    def read(a=aux,h=pin,s=r["seal"],**kw):return read_candidates(p,s,a,h,contract,**kw)
    q=read()
    assert q["scope"]==SCOPE and not q["formal_provider_run"] and q["acceptedClaims"]==0
    assert len(q["review"]["findings"])==7 and len(q["plans"])==4
    assert sum(f["kind"]=="TRANSFERABLE_PATTERN" for f in q["review"]["findings"])==1
    for lang in ("zh","en"):
        z=read(kind="CROSS_LANGUAGE_COVER",target_language=lang)["plans"]
        assert len(z)==1 and z[0]["readiness"]=="NEEDS_INPUT" and z[0]["rights_check"]=="REQUIRED_BEFORE_EXECUTION"
    assert len(read(kind="REARRANGEMENT")["plans"])==1
    assert not read(target_language="ja")["plans"]
    def rejects(fn):
        try:fn()
        except (ValueError,OSError,KeyError):return
        raise AssertionError("invalid candidate accepted")
    rejects(lambda:read(h="0"*64));rejects(lambda:read(s="0"*64))
    with tempfile.TemporaryDirectory() as td:
        a=pathlib.Path(td)/"candidate";shutil.copytree(aux,a)
        f=a/r["song"]/"song-review.json";f.write_bytes(f.read_bytes()+b" ")
        rejects(lambda:read(a=a))
    assert sap.verify(p,expected_seal=r["seal"])==p.name
    rows.append({"song":r["song"],"findings":7,"plans":4,"zh":1,"en":1,"transferable_patterns":1,"negative_checks":3,"source_seal_unchanged":True})
sap.put_json(out,{"rows":rows,"acceptedClaims":0,"formal_provider_run":False})
print(json.dumps(rows,ensure_ascii=False));print("RECEIPT",sap.file_sha(out))
