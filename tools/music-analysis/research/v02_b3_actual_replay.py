import pathlib, json, hashlib, sys, unittest
import v02_policy_replay as replay
import v02_batch3_feedback as fb
import v02_cohort_outcomes as cohort
import v02_policy_reference_bridge as bridge
w=pathlib.Path.home()/"audio-kg-full-two-r10/operator/sap-t05-runtime-2eeed70"
p=w/"v02-b3-dev-45-60-resume-244-d6fedc30"
pin="160cb36a6710b4eeb705287d1eb1795b53da9f3fe9e8dd20d7eabb8100f465d9"
head="d6fedc30a2434e5016208f27402ab8965f9a8db8"
old=w/"v02-b3-dev-41-60-244-0ca321d4/wave-41"
first=(old,"0ca321d4302e1e5b02b37862b14fe9e207029e54",41,"35425f3b705d56a13722256eca0d422938b322e68d58e9308faf5057ebe57170","228b2fa2a6240496a706a2c863a20ff78a8b023b68be194d628d93dfd1a82473")
z=fb.read(p/"result.private.json",pin)
assert z["head"]==head and z["heldout_decodes"]==z["acceptedClaims"]==0
rows=fb.load_wave(*first)+fb.load(p,pin,head)
report=fb.read(w/"v02-b3-capability-full-244-d6fedc30/feedback.json","836f9a449359224458fa0b6a1d6e1384fd470ad4aa632a8bd2accb73505291b2")
derived=fb.aggregate(rows)
assert all(derived[k]==report[k] for k in derived)
outcome=cohort.reconcile(report,z["failed_sources"],terminal=True)
specs=[first]+[(p/("wave-"+str(x["ordinals"][0])),head,x["ordinals"][0],x["batch_sha256"],x["candidate"]["result_sha256"]) for x in z["waves"]]
items=[]; bridge_items=[]
for spec in specs:
 items+=replay.load_wave(*spec)
 bridge_items+=bridge.load_wave(*spec)
assert len(items)==len(bridge_items)==28
result=replay.evaluate(items)
preds,budgets=bridge.build(bridge_items)
assert len(preds)==28
for name in ("first","representative"):
 assert budgets[name]["half"]["selected"]==result[name]["variants"][1]["selected"]
 assert budgets[name]["all_gaps"]["selected"]==result[name]["variants"][2]["selected"]
 for variant,route in [(0,"raw_fusion"),(1,"gap_half"),(2,"gap_all")]:
  total=sum(sum(q["end_frame"]-q["start_frame"] for q in r["predictions"][route] if q["label"] is not None)/r["rate"] for k,r in preds.items() if (k[1]==0)==(name=="first"))
  assert abs(total-result[name]["variants"][variant]["candidate_seconds"])<1e-8
full=dict(format="audio-kg-r82-r3-actual-row-replay/1",source_resume_sha256=pin,source_feedback_sha256="836f9a449359224458fa0b6a1d6e1384fd470ad4aa632a8bd2accb73505291b2",cohort=outcome,policy_replay=result,bridge_prediction_intervals=len(preds),independent_accuracy="NOT_ASSESSED",acceptedClaims=0,new_audio_calls=0)
raw=json.dumps(full,sort_keys=True,allow_nan=False,separators=(",",":")).encode()
print("R3_REPLAY "+json.dumps(dict(result_sha256=hashlib.sha256(raw).hexdigest(),**full),sort_keys=True))

