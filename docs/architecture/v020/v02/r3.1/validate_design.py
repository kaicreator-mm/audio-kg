import json,pathlib,copy,subprocess,re
p=pathlib.Path(__file__).parent
d=json.loads((p/"TASK_DAG.json").read_text());r=json.loads((p/"REUSE-INDEX.json").read_text())
def validate(d,r):
 ns=d["nodes"];by={n["id"]:n for n in ns};assert len(ns)==len(by)==12
 levels={};vis=set()
 def walk(i):
  assert i in by and i not in vis
  if i in levels:return levels[i]
  vis.add(i);a=by[i]["deps"];assert len(a)==len(set(a)) and i not in a
  levels[i]=1+max((walk(x) for x in a),default=-1);vis.remove(i);return levels[i]
 for i in by:walk(i)
 def anc(i):return set(by[i]["deps"])|set().union(*(anc(j) for j in by[i]["deps"]))
 assert d["counts"]=={"nodes":len(ns),"edges":sum(len(n["deps"]) for n in ns)}
 assert all(n["state"]=="PLANNED" and n["release_required"] and n["deliverable"] and n["acceptance"] for n in ns)
 assert set(d["r3_migration"])=={"R%02d"%i for i in range(12)}
 assert all(v and set(v)<=set(by) for v in d["r3_migration"].values())
 assert {"A00","A01","A02","B01","B02","B03"}<=anc("C01")
 assert "C02" not in anc("C03") and "C01" in anc("C03")
 assert {"C02","D01","D02","C03"}<=anc("D03")
 g=d["gates"]
 assert g=={"B5":"LOCKED","new_gemini_calls_authorized":0,"prior_gemini_calls_consumed":5,"gpu_authorized":False,"production_adoption":False,"original_cohorts_unchanged":True,"r2_obligations_unchanged":True,"r3_obligations_unchanged":True,"PR372":"UNACCEPTED","FCPE":"LICENSE_HOLD","actual_open_set":"BLOCKED_SSH"}
 assert d["status"]=="FROZEN_CANDIDATE_PENDING_INDEPENDENT_DELTA_ACCEPTANCE_AND_ACTIVATION"
 assert r["base_head"]==d["base_head"] and r["base_tree"]==d["base_tree"]
 assert r["status"]=="DESIGN_INDEX_NOT_RUNTIME_REGISTRY"
 cs=r["candidates"];assert len(cs)==25 and {x["id"] for x in cs}=={"C%02d"%i for i in range(1,26)}
 assert all(x["adopted"] is False and x["consumer"] in by and x["reason"] for x in cs)
 assert next(x for x in cs if x["id"]=="C24")["state"]=="ACCEPTANCE_HOLD"
 gs={x["id"]:x for x in r["groups"]};assert len(gs)==len(r["groups"])==12
 assert all(x["consumer"] in by and x["assets"] and x["evidence"] and x["scope"] for x in gs.values())
 assert len(r["requirements"])==12 and {x["reuse"] for x in r["requirements"]}==set(gs)
 assert all(x["task"] in by and x["metric"] for x in r["requirements"])
 return levels
levels=validate(d,r)
md=(p/"TASK_DAG.md").read_text()
assert re.findall(r"^\| ([A-D]\d\d) \| P[01] \|",md,re.M)==[n["id"] for n in d["nodes"]]
for n in d["nodes"]:assert n["deliverable"] in md and n["acceptance"] in md
def node(d,i):return next(x for x in d["nodes"] if x["id"]==i)
def reject(f):
 a,b=copy.deepcopy(d),copy.deepcopy(r);f(a,b);a["counts"]["edges"]=sum(len(x["deps"]) for x in a["nodes"])
 try:validate(a,b)
 except (AssertionError,KeyError,RecursionError):return
 raise AssertionError("negative accepted")
neg=[lambda a,b:node(a,"A00")["deps"].append("D03"),lambda a,b:node(a,"D03")["deps"].remove("C02"),lambda a,b:node(a,"C03")["deps"].append("C02"),lambda a,b:a["gates"].update(B5="OPEN"),lambda a,b:a["gates"].update(new_gemini_calls_authorized=5),lambda a,b:a["r3_migration"].pop("R07"),lambda a,b:b["candidates"].pop(),lambda a,b:b["candidates"][0].update(adopted=True),lambda a,b:b["groups"][0].update(assets=[]),lambda a,b:node(a,"A00").update(state="DONE"),lambda a,b:a["gates"].update(actual_open_set="PASSED")]
for f in neg:reject(f)
# Exact parent tree list supplied from GitHub, never infer path existence.
import sys
if len(sys.argv)!=2:raise SystemExit("usage: validate_design.py BASE_TREE_JSON")
tree=json.loads(pathlib.Path(sys.argv[1]).read_text())
assert tree["sha"]==d["base_tree"] and not tree.get("truncated",False)
paths={x["path"]:x["sha"] for x in tree["tree"] if x["type"]=="blob"}
needed=set(d["parent_contracts"].values())
for g in r["groups"]:needed.update(g["assets"]+g["evidence"])
assert needed<=set(paths),sorted(needed-set(paths))
print(json.dumps({"status":"PASS_SCOPED_STATIC_DESIGN","counts":d["counts"],"layers":max(levels.values())+1,"r3_mapped":len(d["r3_migration"]),"candidate_dispositions":len(r["candidates"]),"reuse_groups":len(r["groups"]),"requirements":len(r["requirements"]),"exact_base_paths_verified":len(needed),"negative_cases":len(neg),"independent_review":"NOT_RUN","runtime":"NOT_RUN"}))
