"""Structural admission evidence validator (not source execution or quality)."""
import json,pathlib
root=pathlib.Path(__file__).parent
p=json.loads((root/"RESEARCH-ADMISSION.json").read_text())
q=json.loads((root.parent/"QUALIFICATION-POLICY.json").read_text())
a=json.loads((root.parents[1]/"r4.2/a05/DEV-ADMISSION.json").read_text())
assert p["status"]=="CANDIDATE_ACCEPT_SCOPED_RESEARCH_ADMISSION_ONLY"
assert p["activation"]=="#402/7629243514" and p["base"]=="2ce48bc90c1f331f5c2b8b24d738adda1fa284ed"
assert p["rights"]==a["rights"] and p["source_scope"]["fixed_dev"]==a["material"]["fixed_dev_ids"]
assert p["source_scope"]["heldout"]==p["source_scope"]["b5"]=="CLOSED"
assert p["source_scope"]["reject_ids"]==a["material"]["reject_ids"]
r=p["current_source_receipt"];assert r["exit"]==0 and r["complete"]["rows"]==3
assert [v["id"] for v in r["rows"]]==["001","011","021"]
assert r["complete"]["manifest_sha256"]==a["material"]["receipt"]["complete"]["manifest_sha256"]
for k in ("python","python_sha256","numpy","scipy","ffmpeg_sha256","ffmpeg_version","threads"):assert r["runtime"][k]==a["material"]["receipt"]["runtime"][k]
for x in r["rows"]:
 y=next(v for v in a["material"]["receipt"]["rows"] if v["id"]==x["id"])
 for k in ("audio_sha256","label_sha256","normalized_pcm_sha256","frames","rate","channels","sample_bytes","intervals","strict_clock"):assert x[k]==y[k]
assert r["complete"]["new_render_count"]==r["complete"]["source_writes"]==0
assert all(r["complete"][k] is False for k in ("model_inference","raw_export","heldout_read","gpu"))
hist=p["existing_runnable_path"]["actual_historical_baseline_rows"]
assert [v["id"] for v in hist]==["001","011","021"]
for v,g,x in zip(hist,a["scope"]["guarded_inputs"],r["rows"]):
 assert v["injection"]["input_sha256"]==g["original_pcm_sha256"]==x["normalized_pcm_sha256"]
 assert v["injection"]["output_sha256"]==g["injected_pcm_sha256"]==v["bypass"]["input_sha256"]==v["bypass"]["output_sha256"]==v["correction"]["input_sha256"]
 assert v["correction"]["output_sha256"]==g["historical_corrected_pcm_sha256"]
 assert v["duration_delta_frames"]==g["historical_duration_delta_frames"] and not v["exact_duration_pass"] and v["actual_candidate_pairs"]==0
m={v["id"]:v for v in p["unit_matrix"]};u={v["id"]:v for v in q["unit_gates"]}
assert len(m)==len(p["unit_matrix"])==len(u)==22 and set(m)==set(u)
for k,v in m.items():
 t=u[k]["minimum_research"]
 assert v["objective_gate_ids"]==t["mandatory_objective_gate_ids"] and v["preservation_gate_ids"]==t["mandatory_preservation_gate_ids"]
 assert v["additional_gate_ids"]==[g["id"] for g in t.get("additional_required",[])]
 assert v["reference_contract"]==t["reference_contract"] and v["minimum_profile"]==t["minima_profile"] and v["comparator"]==t["mature_baseline"] and v["bypass"]==t["bypass"]
 assert v["reason"] and v["research_quality"]==v["professional_quality"]=="NOT_ASSESSED" and not v["execution_authority"] and v["actual_candidate_pairs"]==0
 assert v["scope_state"]==("LIMITED_EXISTING_KNOWN_SHIFT_BASELINE_REFERENCE_PATH" if k=="vocal.pitch.shift" else "HOLD")
 assert v["source_ids"]==(["001","011","021"] if k=="vocal.pitch.shift" else [])
assert len(p["frontier_matrix"])==4
for v,t in zip(p["frontier_matrix"],q["mandatory_frontier_objectives"]):
 assert all(v[k]==x for k,x in t.items()) and v["state"]=="HOLD" and v["actual_candidate_pairs"]==0 and not v["execution_authority"]
s=p["summary"];assert (s["required_units"],s["limited_baseline_reference_paths"],s["hold_units"],s["required_lanes"],s["hold_lanes"],s["actual_D03_pairs"],s["actual_D03_denominator"],s["new_positive_research_quality"])==(22,1,21,4,4,0,22,0)
assert all(s[k] is False for k in ("professional_qualification","execution_authority","production","r5"))
assert p["existing_runnable_path"]["quality"]=="NOT_ASSESSED" and p["existing_runnable_path"]["actual_new_renders"]==0
print("PASS scoped admission structure: actual 3/3 current references, historical guarded baseline only, 22 unit + 4 lane dispositions, no D03/quality/rights expansion")
