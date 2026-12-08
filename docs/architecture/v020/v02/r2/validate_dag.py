import json,pathlib,copy,re
p=pathlib.Path(__file__).parent
d=json.loads((p/"TASK_DAG.json").read_text())
def validate(x):
 ns=x["nodes"]; ids=[n["id"] for n in ns]; assert len(ids)==len(set(ids))
 by={n["id"]:n for n in ns}; levels={}; visiting=set()
 def walk(i):
  assert i in by and i not in visiting
  if i in levels:return levels[i]
  visiting.add(i); deps=by[i]["deps"]; assert len(deps)==len(set(deps)) and i not in deps
  levels[i]=1+max((walk(j) for j in deps),default=-1); visiting.remove(i);return levels[i]
 for i in ids:walk(i)
 def anc(i):return set(by[i]["deps"])|set().union(*(anc(j) for j in by[i]["deps"]))
 assert {"F04","F05"}<=anc("F06") and {"F06","F03","E06"}<=anc("G01")
 assert {"E03","E04"}<=anc("E05") and {"E01","D02","D03","D04"}<=anc("E02")
 assert {"F01","D01"}<=anc("E01") and {"F02","E05"}<=anc("E06")
 assert x["counts"]=={"nodes":len(ids),"edges":sum(len(n["deps"]) for n in ns),"layers":max(levels.values())+1}
 assert x["cohorts"]["B5"]=="LOCKED" and x["cohorts"]["canary"]=={"count":5,"within":"E08 valid existing 18","new_sources":0}
 assert x["cohorts"]["original"]=={"dev":60,"iteration":20,"locked_final":20} and x["cohorts"]["cycles"]==["E08","E09","E10"] and x["cohorts"]["fixed_per_cycle"]==20 and x["cohorts"]["E10_new_max"]==20
 assert x["baseline"]["engineering_terminal"]==x["baseline"]["valid"]+x["baseline"]["failed"]==260
 assert not x["baseline"]["E08"]["full_exit"] and not x["baseline"]["E09"]["full_exit"] and x["baseline"]["pilot"]["staging_only"]
 assert x["parent_dag"]=={"nodes":32,"edges":67,"historical_closed":31,"unchanged":True}
 old=json.loads((p.parent/"TASK_DAG.json").read_text())
 assert set(x["r1_migration"])=={n["id"] for n in old["nodes"]} and all(v and set(v)<=set(ids) for v in x["r1_migration"].values())
 assert x["status"]=="FROZEN_CANDIDATE_PENDING_INDEPENDENT_REVIEW_AND_ACTIVATION"
 assert all(n["state"]=="PLANNED" and n["deliverable"] and n["acceptance"] and n["owner_issue"]==244 and n["release_required"] for n in ns)
 return levels
levels=validate(d); md=(p/"TASK_DAG.md").read_text()
assert re.findall(r"^\| ([A-G]\d\d) \| P[01] \|",md,re.M)==[n["id"] for n in d["nodes"]]
for n in d["nodes"]:assert f"### {n['id']} — {n['title']}" in md and n["deliverable"] in md and n["acceptance"] in md
def node(x,i):return next(n for n in x["nodes"] if n["id"]==i)
def reject(mut):
 x=copy.deepcopy(d);mut(x)
 # recalculate edge counts for dependency mutations so semantic gating is tested
 x["counts"]["edges"]=sum(len(n["deps"]) for n in x["nodes"])
 try:validate(x)
 except (AssertionError,KeyError,RecursionError):return
 raise AssertionError("negative not rejected")
neg=[lambda x:node(x,"A00")["deps"].append("G03"),lambda x:node(x,"F06")["deps"].remove("F05"),lambda x:node(x,"E05")["deps"].remove("E04"),lambda x:x["cohorts"].update(B5="OPEN"),lambda x:x["cohorts"]["canary"].update(new_sources=5),lambda x:x["r1_migration"].pop("B03"),lambda x:x["baseline"]["E09"].update(full_exit=True),lambda x:node(x,"A00").update(state="DONE"),lambda x:node(x,"G01")["deps"].remove("F06"),lambda x:x["nodes"].append(copy.deepcopy(x["nodes"][0]))]
for m in neg:reject(m)
print(json.dumps({"status":"PASS_SCOPED_STATIC_DESIGN_CHECK","counts":d["counts"],"r1_mapped":len(d["r1_migration"]),"negative_cases":len(neg),"independent_review":"NOT_RUN","runtime":"NOT_RUN"}))
