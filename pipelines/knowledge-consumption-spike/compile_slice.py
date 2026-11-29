"""Read committed exact source data; compile a reversible bounded sidecar."""
import hashlib,json,pathlib,subprocess,sys
BASE="c18ffcd7f77b2bcfe6ece77d86689ab98e82be98"
KG_BASE="7d4068980b750af2beaa97665219e2d950b3cc9e"
KG_TREE="cda3bac9c7b3ee9070dc7cfa610e7ce8f6b58338"
def git(*args):
    return subprocess.check_output(["git",*args])
def read(ref,p):
    return git("show",ref+":"+p)
def blob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def compile_slice():
    if git("rev-parse",KG_BASE+"^{tree}").decode().strip()!=KG_TREE:raise ValueError("tree drift")
    old=json.loads(read(BASE,"pipelines/music-analysis/knowledge-context.json"))
    cov=json.loads(read(BASE,"queries/integration/coverage.json"))
    if (cov["base"],cov["tree"])!=(KG_BASE,KG_TREE):raise ValueError("coverage drift")
    index=json.loads(read(BASE,"queries/integration/controller-input.json"))
    records={};edges=[];bindings=[]
    for entry in index["entries"]:
        m=read(KG_BASE,entry["manifest"]); p=read(KG_BASE,entry["pack"])
        if blob(m)!=entry["manifestBlob"] or blob(p)!=json.loads(m)["packBlob"]:raise ValueError("asset drift")
        pack=json.loads(p)
        for r in pack["records"]:
            rid=r["id"]+"@"+str(r["revision"])
            if rid in records:raise ValueError("duplicate record")
            records[rid]=r
        edges.extend(pack["edges"]);bindings.extend(pack["bindings"])
    selected={}
    for rid,c in old["claims"].items():
        r=records[rid];ctx=records[r["context"]]
        req=[e for e in edges if e["from"]==rid and e["type"]=="requires"]
        support=[e for e in edges if e["from"]==rid and e["type"]=="supported_by"]
        if r["status"]!="CANDIDATE" or sorted(e["to"] for e in req)!=c["requires"] or r["statement"]!=c["statement"] or ctx["condition"]!=c["condition"] or r["limits"]!=c["limits"]:raise ValueError("claim drift")
        ev={e["to"]:records[e["to"]] for e in support}
        src={s:records[s] for e in ev.values() for s in e["sources"]}
        if any(s["rights"]!="UNKNOWN_NO_IMPORT" for s in src.values()):raise ValueError("rights drift")
        views={v["ref"]:records[v["ref"]] for v in c["cases"]}
        groups={v["group"]:records[v["group"]] for v in views.values()}
        cb=[b for b in bindings if b["view"] in views]
        for vid,v in views.items():
            if v["evidenceKind"]!="SYNTHETIC_EXPECTED_NOT_OBSERVED" or groups[v["group"]]["claim"]!=rid or sum(b["role"]=="PRIMARY_TARGET" and b["claim"]==rid for b in cb if b["view"]==vid)!=1:raise ValueError("case drift")
        selected[rid]={"claim":r,"context":ctx,"requires":req,"support":support,"evidence":ev,"sources":src,"views":views,"groups":groups,"bindings":cb}
    if len(selected)!=44 or sum(len(r["views"]) for r in selected.values())!=128:raise ValueError("slice drift")
    return {"format":"kg-consumption-spike/1","base":BASE,"kgBase":KG_BASE,"kgTree":KG_TREE,"claims":selected,"policy":old["policy"],"acceptedClaims":0}
if __name__=="__main__":
    pathlib.Path(sys.argv[1]).write_text(json.dumps(compile_slice(),ensure_ascii=False,sort_keys=True,indent=2)+"\n")
