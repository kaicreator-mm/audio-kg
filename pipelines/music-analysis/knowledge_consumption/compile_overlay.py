"""Bounded research overlay from exact released candidate assets; standard library only."""
import hashlib,json,pathlib,sys
P=pathlib.Path
BASE="7d4068980b750af2beaa97665219e2d950b3cc9e"
TREE="cda3bac9c7b3ee9070dc7cfa610e7ce8f6b58338"
MY={"K02-CL-CO-36@1","K13-CL-LA02@1","K13-CL-LA03@1","K13-CL-LA11@1","K13-CL-LA13@1","K16-CL-MU22@1"}
# Deliberately conservative: LA13 has mixed-language evidence and an unconditional MY dependency.
TRAD={"K02-CL-CO-36@1","K13-CL-LA03@1","K16-CL-MU22@1"}
MODES={"K13-CL-LA02@1":"speech","K13-CL-LA03@1":"singing","K02-CL-CO-36@1":"singing"}
COMPARE=MY|{"K17-CL-MC22@1","K15-CL-GV14@1","K15-CL-GV17@1"}
LANGS=["my","zh","en","ja"]
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def ref(r):return r["id"]+"@"+str(r["revision"])
def compile(root):
    root=P(root)
    # Pin the selector and corpus index independently of editable worktree metadata.
    for name,digest in {"pipelines/music-analysis/knowledge-context.json":"2057ce769fe5cf3911f2740e036fa64431221bdcdce6330cf9949412495e7f69","queries/integration/coverage.json":"107d19111f0582fdda7bfae90accea4c141330a7b7f1d33027eb29324c2a3d31","queries/integration/controller-input.json":"310b1be2c18b8d9e97eed87edc969d8b7c075e7077fdc3b1ff3c200d58437903"}.items():
        need(hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,"frozen index drift")
    old=read(root/"pipelines/music-analysis/knowledge-context.json")
    cov=read(root/"queries/integration/coverage.json")
    idx=read(root/"queries/integration/controller-input.json")
    need((cov["base"],cov["tree"])==(BASE,TREE),"KG base")
    need(len(idx["entries"])==19 and len(cov["modules"])==19,"owners")
    modules={m["owner"]:m for m in cov["modules"]}
    rec={};edges=[];bindings=[];packids={}
    for item in idx["entries"]:
        mb=(root/item["manifest"]).read_bytes(); pb=(root/item["pack"]).read_bytes()
        m=json.loads(mb);p=json.loads(pb);c=modules[p["owner"]]
        need(blob(mb)==item["manifestBlob"]==c["manifestBlob"] and blob(pb)==m["packBlob"]==c["packBlob"],"pack drift")
        packids[p["owner"]]={"packBlob":blob(pb),"manifestBlob":blob(mb)}
        for r in p["records"]:
            i=ref(r);need(i not in rec,"duplicate record");rec[i]=r
        edges.extend(p["edges"]);bindings.extend(p["bindings"])
    selected=old["claims"];need(len(selected)==44,"pilot claim count")
    roots={i for v in old["policy"].values() for i in v["roots"]}
    need(len(roots)==32 and MY<=set(selected),"pilot roots/scope")
    claims={}
    for i,o in selected.items():
        r=rec[i];need(r["type"]=="Claim" and r["status"]=="CANDIDATE" and r["statement"]==o["statement"],"claim drift")
        ctx=rec[r["context"]];need(ctx["condition"]==o["condition"] and r["limits"]==o["limits"],"context drift")
        deps=sorted(e["to"] for e in edges if e["from"]==i and e["type"]=="requires")
        need(deps==o["requires"] and set(deps)<=set(selected),"dependency drift")
        evs=[rec[e["to"]] for e in edges if e["from"]==i and e["type"]=="supported_by"]
        sources={s:rec[s] for e in evs for s in e["sources"]}
        need(evs and all(e["type"]=="Evidence" for e in evs) and set(sources)=={s["ref"] for s in o["sources"]},"source binding")
        need(all(s["type"]=="Source" and s["rights"]=="UNKNOWN_NO_IMPORT" and all(f in s for f in ("grade","version","uri","locator","anchor")) for s in sources.values()),"source metadata")
        cases=[]
        for v in o["cases"]:
            raw=rec[v["ref"]];g=rec[raw["group"]]
            b=[x for x in bindings if x["view"]==v["ref"] and x["role"]=="PRIMARY_TARGET"]
            need(g["claim"]==i and len(b)==1 and b[0]["claim"]==i and raw["evidenceKind"]=="SYNTHETIC_EXPECTED_NOT_OBSERVED","case identity")
            cases.append({"group":g,"view":raw,"binding":b[0],"all_bindings":[x for x in bindings if x["view"]==v["ref"]]})
        claims[i]={"claim":r,"context":ctx,"requires":deps,"required_edges":[e for e in edges if e["from"]==i and e["type"]=="requires"],"support_edges":[e for e in edges if e["from"]==i and e["type"]=="supported_by"],"evidence":evs,"sources":sources,"cases":cases,
            "scope":{"languages":["my"] if i in MY else LANGS,"tradition":"MYANMAR_TRADITION_VERIFIED" if i in TRAD else None,
                "vocal_mode":MODES.get(i),"usage":"COMPARATIVE_REFERENCE_ONLY" if i in COMPARE else "REVIEW_GUIDANCE_ONLY"}}
    need(sum(len(v["cases"]) for v in claims.values())==128,"case count")
    policies={n:list(v["roots"]) for n,v in old["policy"].items()}
    # Explicit per-claim annotation, not a rewrite of Claim.kind or source assertions.
    from .annotations import annotate
    from .semantic import annotate_semantics,CONTRACTS
    need(set(CONTRACTS)==set(claims),"semantic contract coverage")
    for i in claims:
        claims[i]["annotation"]=annotate(i,claims[i],claims,policies)
        claims[i]["semantic"]=annotate_semantics(i,claims[i])
        from .predicates import annotate as predicate_annotate
        claims[i]["semantic"]["typed_contract"]=predicate_annotate(i,claims[i])
        from .targets import annotate as target_annotate
        claims[i]["semantic"]["goal_contract"]=target_annotate(i,claims[i])
    return {"format":"audio-kg-consumption-overlay/2","status":"CANDIDATE_RESEARCH_ONLY","acceptedClaims":0,"base":BASE,"tree":TREE,"packids":packids,"policies":policies,"claims":claims}
if __name__=="__main__":
    d=compile(sys.argv[1]);pathlib.Path(sys.argv[2]).write_text(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    print("claims",len(d["claims"]),"cases",sum(len(v["cases"]) for v in d["claims"].values()),"owners",len(d["packids"]))
