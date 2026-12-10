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
    index={};owners={};coverage={};new_evidence={}
    for f in fragments:
        need(f.get("format")==FORMAT and isinstance(f.get("owner"),str) and f["owner"],"fragment identity")
        need(isinstance(f.get("records"),list) and isinstance(f.get("roles"),dict),"fragment shape")
        for e in f.get("evaluations",[]):
            need(isinstance(e,dict) and set(e)=={"id","receipt_sha256","scope","result"} and pin(e["receipt_sha256"])
                 and isinstance(e["id"],str) and e["id"].startswith(f["owner"]+":")
                 and e["id"] not in history and e["id"] not in new_evidence
                 and isinstance(e["scope"],str) and e["scope"].strip()
                 and e["result"] in ("PASS","FAIL","LIMITED","NOT_ASSESSED"),"evaluation identity")
            new_evidence[e["id"]]=e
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
    evidence_index={**history,**new_evidence}
    for k,r in index.items():
        kind=r["kind"];status=r["state"];rank=RANK.get(status,0)
        refs=r.get("refs",{});need(isinstance(refs,dict) and set(refs)<=set(TYPES[kind]),"reference type")
        for field,values in refs.items():
            need(isinstance(values,list) and len(set(values))==len(values),"reference list")
            for v in values:need(v in index and index[v]["kind"]==TYPES[kind][field],"dangling/wrong typed reference")
        evidence=r.get("evidence",[])
        need(isinstance(evidence,list) and len(set(evidence))==len(evidence) and all(v in evidence_index for v in evidence),"historical evidence reference")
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
            need(bool(evidence) and all(new_evidence[v]["result"] in ("PASS","LIMITED") for v in evidence if v in new_evidence) and verify_evidence(r,tuple(evidence_index[v] for v in evidence)) is True,"actual evidence unresolved")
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
            "evaluations":{k:new_evidence[k] for k in sorted(new_evidence)},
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


def bind_consumer(index, expected_sha, role, capability, implementation, combination,
                  adaptation_sha, qualification_sha, *, authorize):
    """Pin one exact qualified role/implementation/combination to consumer use.
    A catalog snapshot alone cannot authorize current execution. Do not
    implicitly choose latest revisions or treat DISCOVERED/limited as eligible.
    """
    need(pin(expected_sha) and sha(canonical(index))==expected_sha,"registry anchor")
    rows=index["records"];need(role in index["roles"],"consumer role")
    need(capability in index["roles"][role]["capabilities"],"consumer capability role")
    need(all(k in rows for k in (capability,implementation,combination)),"consumer revision")
    cap,impl,combo=(rows[k] for k in (capability,implementation,combination))
    need(cap["kind"]=="CAPABILITY" and impl["kind"]=="IMPLEMENTATION" and combo["kind"]=="COMBINATION","consumer record kind")
    need(cap["state"]=="QUALIFIED" and combo["state"]=="QUALIFIED"
         and RANK.get(impl["state"],0)>=3,"consumer qualification")
    need(implementation in cap["refs"]["implementations"] and capability in combo["refs"]["capabilities"],
         "consumer exact relationship")
    need(pin(adaptation_sha) and pin(qualification_sha)
         and impl.get("adaptation_sha256")==adaptation_sha and cap.get("adaptation_sha256")==adaptation_sha
         and combo.get("qualification_sha256")==qualification_sha and cap.get("qualification_sha256")==qualification_sha,
         "consumer decision lineage")
    out=dict(format="audio-kg-capability-consumer-binding/1",registry_sha256=expected_sha,
             role=role,capability=capability,implementation=implementation,combination=combination,
             adaptation_sha256=adaptation_sha,qualification_sha256=qualification_sha)
    need(callable(authorize) and authorize(canonical(out)) is True,"consumer current authority")
    return canonical(out)


def extend_index(base, fragment, *, base_sha256, verify_git, verify_evidence, verify_qualification):
    """Append a verified new-ID fragment to the existing exact canonical index.

    The caller must resolve the base anchor from trusted immutable bytes. Existing
    revisions/evidence/role coverage are inherited, not requalified or rewritten.
    Only independent new IDs and a self-contained typed closure are admitted.
    """
    need(pin(base_sha256) and sha(canonical(base))==base_sha256 and base.get("format")==FORMAT,"base index anchor")
    need(set(base)=={"format","records","evaluations","roles"},"base index shape")
    roles=set(fragment["roles"])
    need(roles and roles<=set(base["roles"]),"new role not admitted")
    delta=build([fragment],roles,base["evaluations"],verify_git=verify_git,
                verify_evidence=verify_evidence,verify_qualification=verify_qualification)
    need(not (set(base["records"]) & set(delta["records"])),"record revision collision")
    need(not ({r["id"] for r in base["records"].values()} & {r["id"] for r in delta["records"].values()}),"record ownership collision")
    need(not (set(base["evaluations"]) & set(delta["evaluations"])),"evaluation collision")
    # Canonical byte copy prevents caller mutations of the verified ancestor.
    out=json.loads(canonical(base))
    out["records"].update(json.loads(canonical(delta["records"])))
    out["evaluations"].update(json.loads(canonical(delta["evaluations"])))
    for role,v in delta["roles"].items():
        slot=out["roles"][role]
        slot["capabilities"]=sorted(set(slot["capabilities"])|set(v["capabilities"]))
        gaps={(g["owner"],g["reason"]) for g in slot["gaps"]+v["gaps"]}
        slot["gaps"]=[{"owner":o,"reason":r} for o,r in sorted(gaps)]
    for k in delta["records"]:
        query(out,k)
    return out
