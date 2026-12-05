"""R8.1 R00A: thin file registry; discovery is never execution admission."""
import hashlib
import json
import re
from pathlib import PurePosixPath

FORMAT="audio-kg-technical-assets/1"
KINDS=("TOOL","ALGORITHM","PAPER","IMPLEMENTATION","CAPABILITY","COMBINATION")
STATES=("DISCOVERED","PRESENT","IMPLEMENTED","EVALUATED","ADAPTED","QUALIFIED","LIMITED","REJECTED","DEFERRED","BLOCKED")
TYPES={
 "TOOL":{}, "ALGORITHM":{"papers":"PAPER"}, "PAPER":{},
 "IMPLEMENTATION":{"tools":"TOOL","algorithms":"ALGORITHM","papers":"PAPER"},
 "CAPABILITY":{"implementations":"IMPLEMENTATION"},
 "COMBINATION":{"capabilities":"CAPABILITY"},
}
RANK={"DISCOVERED":0,"PRESENT":0,"IMPLEMENTED":1,"EVALUATED":2,"ADAPTED":3,"QUALIFIED":4}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def pin(x,n=64):return isinstance(x,str) and re.fullmatch("[0-9a-f]{"+str(n)+"}",x) is not None
def key(r):return r["id"]+"@"+str(r["version"])
def _path(x):
    return isinstance(x,str) and x and not PurePosixPath(x).is_absolute() and ".." not in PurePosixPath(x).parts and "\\" not in x

def build(fragments,roles,history,*,verify_git,verify_evidence,verify_qualification):
    """Build exact revision index from independent fragments, never latest-by-ID.
    Authority callbacks resolve actual evidence; unknown does not promote status.
    """
    need(isinstance(roles,set) and roles and isinstance(history,dict),"registry context")
    need(all(callable(x) for x in (verify_git,verify_evidence,verify_qualification)),"registry resolvers")
    index={};owners={};coverage={}
    for f in fragments:
        need(f.get("format")==FORMAT and isinstance(f.get("owner"),str) and f["owner"],"fragment identity")
        need(isinstance(f.get("records"),list) and isinstance(f.get("roles"),dict),"fragment shape")
        for r in f["records"]:
            need(isinstance(r,dict) and r.get("kind") in KINDS and r.get("state") in STATES,"record kind/state")
            need(isinstance(r.get("id"),str) and re.fullmatch("[A-Z][A-Z0-9_-]{2,95}",r["id"]) and type(r.get("version")) is int and r["version"]>0,"record identity")
            need(isinstance(r.get("title"),str) and r["title"] and isinstance(r.get("scope"),str) and r["scope"],"record scope")
            k=key(r);need(k not in index,"duplicate record revision")
            need(r["id"] not in owners or owners[r["id"]]==(f["owner"],r["kind"]),"record owner/kind conflict")
            owners[r["id"]]=(f["owner"],r["kind"]);index[k]=r
        for role,v in f["roles"].items():
            need(role in roles,"unknown role")
            need(isinstance(v,dict) and set(v)=={"capabilities","gap"} and isinstance(v["capabilities"],list)
                 and isinstance(v["gap"],str) and (v["capabilities"] or v["gap"].strip()),"role coverage")
            slot=coverage.setdefault(role,{"capabilities":set(),"gaps":set()})
            need(len(set(v["capabilities"]))==len(v["capabilities"]),"role duplicate")
            slot["capabilities"].update(v["capabilities"])
            if v["gap"].strip():slot["gaps"].add((f["owner"],v["gap"]))
    need(set(coverage)==roles,"role coverage incomplete")
    for k,r in index.items():
        kind=r["kind"];status=r["state"];rank=RANK.get(status,0)
        refs=r.get("refs",{});need(isinstance(refs,dict) and set(refs)<=set(TYPES[kind]),"reference type")
        for field,values in refs.items():
            need(isinstance(values,list) and len(set(values))==len(values),"reference list")
            for v in values:need(v in index and index[v]["kind"]==TYPES[kind][field],"dangling/wrong typed reference")
        evidence=r.get("evidence",[])
        need(isinstance(evidence,list) and len(set(evidence))==len(evidence) and all(v in history for v in evidence),"historical evidence reference")
        if kind=="PAPER":
            need(isinstance(r.get("source"),str) and r["source"].startswith("https://") and bool(r.get("disposition")),"paper source/disposition")
        if kind=="IMPLEMENTATION":
            assets=r.get("assets",[])
            need(isinstance(assets,list),"implementation assets")
            for a in assets:
                need(isinstance(a,dict) and set(a)=={"path","commit","blob"} and _path(a["path"]) and pin(a["commit"],40) and pin(a["blob"],40) and verify_git(a) is True,"implementation git pin")
            if rank>=1:
                need(assets and bool(r.get("entry")) and bool(refs.get("algorithms")),"implementation callable identity")
                need(r.get("license_state")=="VERIFIED" and r.get("runtime_state")=="VERIFIED","implementation license/runtime unresolved")
        if kind=="CAPABILITY":
            need(isinstance(r.get("roles"),list) and r["roles"] and set(r["roles"])<=roles,"capability roles")
            if rank>=1:need(bool(refs.get("implementations")),"capability implementation")
            if rank>=2:
                need(all(RANK.get(index[v]["state"],0)>=2 for v in refs["implementations"]),"capability implementation not evaluated")
        if kind=="COMBINATION" and rank>=1:
            need(bool(refs.get("capabilities")),"combination capabilities")
            if rank>=2:need(all(RANK.get(index[v]["state"],0)>=2 for v in refs["capabilities"]),"combination capability not evaluated")
        if rank>=2:
            need(bool(evidence) and verify_evidence(r,tuple(history[v] for v in evidence)) is True,"actual evidence unresolved")
        if rank>=3:
            need(pin(r.get("adaptation_sha256")) and verify_qualification(r,"adaptation") is True,"adaptation unresolved")
        if rank>=4:
            need(pin(r.get("qualification_sha256")) and verify_qualification(r,"production") is True,"production qualification unresolved")
        if status in ("BLOCKED","DEFERRED","REJECTED","LIMITED"):
            need(isinstance(r.get("reason"),str) and r["reason"].strip(),"restricted state reason")
    for role,v in coverage.items():
        for k in v["capabilities"]:
            need(k in index and index[k]["kind"]=="CAPABILITY" and role in index[k]["roles"],"role capability mismatch")
    return {"format":FORMAT,"records":{k:index[k] for k in sorted(index)},
            "roles":{k:{"capabilities":sorted(coverage[k]["capabilities"]),
                        "gaps":[{"owner":o,"reason":r} for o,r in sorted(coverage[k]["gaps"])]}
                     for k in sorted(coverage)}}

def query(index,record_key):
    """Return the exact typed dependency closure; no implicit revision resolution."""
    rows=index["records"];need(record_key in rows,"unknown record revision")
    found={}
    def visit(k):
        if k in found:return
        r=rows[k];found[k]=r
        for ids in r.get("refs",{}).values():
            for v in ids:visit(v)
    visit(record_key)
    return {k:found[k] for k in sorted(found)}

def paper_implementations(index,paper_key):
    rows=index["records"];need(paper_key in rows and rows[paper_key]["kind"]=="PAPER","paper identity")
    matches={k:r for k,r in rows.items() if r["kind"]=="IMPLEMENTATION" and paper_key in query(index,k)}
    return {"paper":rows[paper_key],"implementations":matches,"disposition":rows[paper_key]["disposition"]}
