"""Read-only design validation. No execution or activation authority."""
import json,sys,pathlib
root=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(__file__).parent
old=json.loads((root.parent/"r4.2/TASK_DAG.json").read_text())
new=json.loads((root/"TASK_DAG.json").read_text())
a=json.loads((root.parent/"r4.1/a04/EVALUATION-ADMISSION.json").read_text())
p=json.loads((root/"QUALIFICATION-POLICY.json").read_text())
x={t["id"]:t for t in old["tasks"]};y={t["id"]:t for t in new["tasks"]}
assert len(x)==len(y)==34 and set(x)==set(y)
assert sum(len(t["depends_on"]) for t in y.values())==90
assert all(x[k]["depends_on"]==y[k]["depends_on"]==y[k]["prior_r42_depends_on"] and x[k]["acceptance"]==y[k]["prior_r42_acceptance"] and x[k]["required_level"]==y[k]["prior_r42_required_level"] and x[k]["priority"]==y[k]["priority"] for k in x)
assert {t["native_issue"] for t in y.values()}==set(range(403,434))|{440,441,442}
assert sum(t["state"].startswith("CLOSED") for t in y.values())==18
assert len([t for t in y.values() if t["state"].startswith("OPEN")])==16
done=set();active=set()
def visit(k):
    assert k not in active
    if k in done:return
    active.add(k)
    for z in y[k]["depends_on"]:visit(z)
    active.remove(k);done.add(k)
for k in y:visit(k)
units={u["id"]:u for f in a["families"] for u in f["units"]}
matrix={u["id"]:u for u in p["unit_gates"]}
assert len(units)==len(matrix)==22 and set(units)==set(matrix)
for k,u in units.items():
    m=matrix[k]
    assert [v["gate"] for v in m["gates"]]==u["gates"]
    assert m["original_fixture_plan"]==u["fixture_plan"] and m["original_controls"]==u["applicable_controls"]
    assert all(g["missing_evidence"]=="NOT_ASSESSED_NEVER_PASS" for g in m["gates"])
assert p["unchanged_budgets"]==a["budgets"]
assert p["minima"]["actual_DEV_coverage"]==22 and p["minima"]["core_research_lanes"]==4
assert p["minima"]["professional_only"]==a["preregistration_minima"]["listening"]
assert p["minima"]["natural_claim_minima"]==a["preregistration_minima"]["natural_reference_units"]
assert p["rights"]["heldout"]==p["rights"]["B5"]=="CLOSED"
assert all(p["rights"][k] is False for k in ("new_source_acquisition","new_use_or_transfer","training","provider","gpu","publication","production","r5"))
assert all(y[k]["required_level"].startswith("R43_") for k in ("A06","F12","F03","D02","E02","F04","F13","Z01"))
assert new["execution_policy"]["production_authority"] is False and new["execution_policy"]["r5_activation"] is False
assert "PENDING" in new["status"] and p["status"]=="DESIGN_CANDIDATE_NOT_ACTIVE"
print("PASS design only: 34 nodes / 90 edges / 18 closed inherited / 16 open / 22 exact original unit gates / 4 core lines / rights unchanged")
