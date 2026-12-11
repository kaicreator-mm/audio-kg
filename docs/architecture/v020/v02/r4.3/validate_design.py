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

# Focused semantic-routing checks; not runtime/scheduler validation.
expected={"vocal.pitch.shift":[[0,1],[2],"continuous"],"vocal.pitch.correct":[[0,2,3],[],"event_and_continuous"],"vocal.pitch.expression":[[0,2],[1],"continuous"],"vocal.formant.control":[[0],[1],"continuous"],"vocal.timbre.restore":[[0,1,4],[2],"continuous"],"vocal.timing.edit":[[0,1],[2,3],"continuous"],"vocal.timing.transient":[[0,3],[2],"continuous"],"vocal.eq.parametric":[[0],[1],"continuous"],"vocal.eq.dynamic":[[0,1],[2],"continuous"],"vocal.dynamics.compress":[[0,1],[2],"continuous"],"vocal.dynamics.deess":[[0,1],[2],"event_and_continuous"],"audio.limit.truepeak":[[0,1],[2,3],"continuous"],"vocal.deplosive":[[0,1],[2],"event_and_continuous"],"vocal.breath.control":[[0,1,2],[3],"event_and_continuous"],"audio.defect.detect":[[0,1],[2],"event"],"audio.denoise":[[0],[1,2],"continuous"],"audio.declip":[[0],[1],"continuous"],"audio.declick":[[0],[1,2],"continuous"],"audio.spectral.repair":[[0],[1,2],"continuous"],"vocal.dereverb":[[0],[1],"continuous"],"vocal.bleed.remove":[[0],[1],"continuous"],"vocal.stem.restore":[[0],[1,2],"continuous"]}
assert set(expected)==set(matrix)
for k,m in matrix.items():
    obj,protect,profile=expected[k];z=m["minimum_research"]
    assert z["mandatory_objective_gate_ids"]==[k+"#"+str(i) for i in obj]
    assert z["mandatory_preservation_gate_ids"]==[k+"#"+str(i) for i in protect]
    assert z["minima_profile"]==profile and z["missing_required"]=="HOLD" and z["objective"] and z["reference_contract"] and z["mandatory_common"]
    assert z["bypass"]=="SAME_INPUT_IMMUTABLE"
    family=next(f for f in a["families"] if f["id"]==m["family"])
    assert z["family_reference_roles"]==family["reference_roles"] and z["family_reference_isolation"]==family["independent_reference_isolation"] and z["mature_baseline"]==family["mature_baseline"]
    assert all(g["gate_id"]==k+"#"+str(i) for i,g in enumerate(m["gates"]))
    assert {g["gate_id"] for g in m["gates"] if g["classification"]=="MANDATORY_RESEARCH_GATE"}==set(z["mandatory_objective_gate_ids"]+z["mandatory_preservation_gate_ids"])
assert sum(len(m["gates"]) for m in matrix.values())==68
assert matrix["vocal.pitch.correct"]["minimum_research"]["additional_required"][0]["id"]=="R43.pitch.correct.withheld_selection"
assert matrix["vocal.pitch.correct"]["minimum_research"]["additional_required"][0]["value"]==80
assert set(matrix["vocal.timbre.restore"]["gates"][3]["research_routing"])=={"formant","phoneme","identity","listening"}
assert matrix["vocal.timing.transient"]["minimum_research"]["additional_required"][0]["id"]=="R43.timing.transient.junction"
assert {q["lane"]:q["unit"] for q in p["mandatory_frontier_objectives"]}=={"F06":"vocal.pitch.correct","F07":"vocal.timbre.restore","F09":"audio.spectral.repair","F10":"vocal.stem.restore"}
assert p["slice_freeze"]["mandatory_gate_exclusion"]=="REJECT" and p["slice_freeze"]["mandatory_truth_missing"]=="HOLD"
fence=new["execution_policy"]["transition_fence"]
assert fence["affected_native_issues"]==sorted(t["native_issue"] for t in y.values())
assert fence["old_revision"]=="R4.2" and fence["new_revision"]=="R4.3" and fence["old_base"]==new["base_head"]
assert fence["status"]=="DESIGN_ONLY_NOT_PUBLISHED" and fence["states"]==["PRECHECK","FENCED","CLAIMS_RECONCILED","DESIGN_INTEGRATED","CONTRACTS_WRITTEN","FINAL_READBACK","ACTIVE_R43"]
assert len(fence["rules"])==6 and "FENCED_HOLD" in fence["rules"][-1]
print("PASS focused design: 22 mandatory objective/preservation maps, 68 original gate objects, 4 substantive lanes, claim-specific split and 34-node transition fence")
