"""Thin implementation-level binding for scoped P03/P04 evaluation.
Not R00A production qualification and never grants dispatch authority.
"""
import hashlib
import pathlib
import sap_v2_contract as c
from pipeline_v2_qualification import pinned_object

def bind(fragments, selections, *, read_asset, read_evidence, authorize):
    """fragments: [(bytes, externally pinned sha256)].
    selections: [(exact capability ID@version, exact implementation ID@version)].
    read_asset(path) reads the actual local implementation bytes.
    read_evidence(sha256) resolves the original actual evaluation receipt bytes.
    """
    records={};evaluations={};pins=[]
    for raw,h in fragments:
        f=pinned_object(raw,h)
        c.need(f["format"]=="audio-kg-technical-assets/1","module registry format")
        pins.append(h)
        for r in f["records"]:
            key=r["id"]+"@"+str(r["version"])
            c.need(key not in records,"module record collision");records[key]=r
        for e in f.get("evaluations",[]):
            c.need(e["id"] not in evaluations,"module evaluation collision");evaluations[e["id"]]=e
    c.need(0<len(selections)<=12 and len(set(selections))==len(selections),"bounded module selection")
    result=[]
    for cap_id,impl_id in selections:
        cap=records[cap_id];impl=records[impl_id]
        c.need(cap["kind"]=="CAPABILITY" and cap["state"] in ("DISCOVERED","LIMITED")
               and impl["kind"]=="IMPLEMENTATION" and impl["state"]=="PRESENT"
               and impl_id in cap["refs"]["implementations"],"scoped module lineage")
        assets=[]
        for a in impl["assets"]:
            b=read_asset(a["path"])
            c.need(isinstance(b,bytes) and hashlib.sha1(("blob "+str(len(b))+chr(0)).encode()+b).hexdigest()==a["blob"],"actual implementation drift")
            assets.append(dict(a))
        ev=[]
        for key in sorted(set(cap["evidence"]+impl["evidence"])):
            e=evaluations[key];h=e["receipt_sha256"];b=read_evidence(h)
            c.need(e["result"] in ("LIMITED","PASS") and c.pin(h) and isinstance(b,bytes) and hashlib.sha256(b).hexdigest()==h,"actual evaluation evidence")
            ev.append(dict(e))
        c.need(assets and ev,"module evidence missing")
        result.append(dict(capability=cap_id,implementation=impl_id,entry=impl["entry"],assets=assets,evaluations=ev))
    raw=c.canonical(dict(format="audio-kg-scoped-module-binding/1",scope="ADAPTATION_EVALUATION_ONLY",registry_sha256=sorted(pins),modules=result,acceptedClaims=0))
    c.need(callable(authorize) and authorize(raw) is True,"scoped binding authority")
    return raw
