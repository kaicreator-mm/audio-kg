"""Read-only re-evaluation contract; no audio, no completion/cache rewrite, no approval.
R3 creates a separately identifiable review candidate from a stored exact context.
A future admission authority can pin independent receipts. Production registry empty.
"""
import json,sqlite3,pathlib
from . import runtime as kr
from .conditions import available,for_rule
APPROVED_REPLAY_RECEIPTS=frozenset()
def digest(obj):return kr.sha(kr.canonical(obj).encode())
def snapshot(db,bundle,profile,content_sha,context_identity):
    if not all(isinstance(x,str) and kr.HEX.fullmatch(x) for x in (content_sha,context_identity)):raise ValueError("invalid identity")
    row=db.execute("SELECT payload FROM stage WHERE content_sha=? AND name='knowledge_context' AND identity=?",(content_sha,context_identity)).fetchone()
    if not row:raise ValueError("context missing")
    old=json.loads(row[0])
    if old.get("status")!="CANDIDATE_KG_GUIDED_REVIEW_REQUIRED":raise ValueError("context status drift")
    if old.get("kg_sha256")!=bundle["sha256"] or old.get("language")!=profile["language"] or old.get("namespace")!=profile["namespace"] or old.get("culture_declared")!=profile["culture"] or old.get("acceptedClaims")!=0:raise ValueError("context/profile drift")
    observations={};seen=set()
    for rule in old["review_rules"]:
        n=rule["observation_stage"];i=rule["stage_identity"]
        if n is None:continue
        if n in seen:raise ValueError("duplicate observation binding")
        seen.add(n)
        r=db.execute("SELECT payload FROM stage WHERE content_sha=? AND name=? AND identity=?",(content_sha,n,i)).fetchone()
        if not r:raise ValueError("observation missing")
        observations[n]={"identity":i,"payload":json.loads(r[0])}
    obs=kr.from_db(db,content_sha,observations)
    if set(obs)!=set(old["method_plans"]):raise ValueError("plan/observation drift")
    # Explicit expected snapshot digest from the reviewer must be checked before replay.
    # Binds actual payload content in addition to stage keys (which are input identities).
    binding={"content_sha":content_sha,"context_identity":context_identity,"context_payload_sha256":digest(old),
             "overlay_sha256":bundle["sha256"],"profile_sha256":digest(profile),
             "measurements":{n:{"identity":r["identity"],"payload_sha256":digest(r["payload"])} for n,r in sorted(obs.items())}}
    return binding,old,obs
def qualified(receipt,reference,binding,stage,claim,required):
    """Pinned independent v2 receipt, exact payload/snapshot and per-claim conditions.
    An approval registry entry is a separate authority decision, not a local assertion.
    """
    if not isinstance(receipt,bytes) or len(receipt)>1024*1024 or kr.sha(receipt) not in APPROVED_REPLAY_RECEIPTS:return False
    if not isinstance(reference,bytes) or len(reference)>8*1024**2:return False
    try:
        r=json.loads(receipt)
        expected={"format":"audio-kg-independent-reference/2","status":"INDEPENDENT_VERIFIED",
          "snapshot_sha256":digest(binding),"stage":stage,"claim_ref":claim,
          "reference_sha256":kr.sha(reference),"reference_conditions":sorted(required)}
        return set(r)==set(expected)|{"review_receipt"} and all(r[k]==v for k,v in expected.items()) and isinstance(r["review_receipt"],str) and bool(r["review_receipt"].strip())
    except (ValueError,TypeError,KeyError):return False

def assess(db,bundle,profile,content_sha,context_identity,expected_snapshot_sha256,receipts=()):
    binding,old,obs=snapshot(db,bundle,profile,content_sha,context_identity)
    if digest(binding)!=expected_snapshot_sha256:raise ValueError("snapshot drift")
    if not isinstance(receipts,(tuple,list)) or len(receipts)>44:raise ValueError("receipt bounds")
    if kr.APPROVED_REFERENCE_DIGESTS:raise RuntimeError("LEGACY_REFERENCE_ADMISSION_DISABLED")
    found=available(obs,content_sha)
    result=kr.review(bundle,profile,obs,old["method_plans"],content_sha,{})
    used=set()
    for rule in result["review_rules"]:
        stage=rule["observation_stage"]
        if stage is None:continue
        scoped=for_rule(obs,stage,content_sha);allowed=set(rule["review_refs"]);states={}
        def walk(i):
            if i in states:return states[i]
            c=bundle["claims"][i];scope=c["scope"];spec=c["semantic"]
            deps=[walk(j) for j in c["requires"]]
            if rule["claim_states"][i]=="NOT_APPLICABLE" or "NOT_APPLICABLE" in deps:status="NOT_APPLICABLE"
            elif i not in allowed or scope["usage"]!="REVIEW_GUIDANCE_ONLY" or scope["tradition"] is not None or scope["vocal_mode"] is not None or not set(spec["candidate_inputs"])<=set(scoped) or any(x!="APPLICABLE" for x in deps):status="INSUFFICIENT_EVIDENCE"
            else:
                matches=[j for j,v in enumerate(receipts) if isinstance(v,(tuple,list)) and len(v)==2 and qualified(v[0],v[1],binding,stage,i,spec["reference_conditions"])]
                used.update(matches);status="APPLICABLE" if matches else "INSUFFICIENT_EVIDENCE"
            states[i]=status;return status
        for i in rule["claim_states"]:walk(i)
        rule["replay_advisory_states"]=states
    return {"format":"audio-kg-reference-replay-candidate/2","status":"REVIEW_REQUIRED_PINNED_REFERENCE_PRESENT" if used else "REVIEW_REQUIRED_NO_APPROVED_REFERENCE",
            "snapshot":binding,"snapshot_sha256":digest(binding),"ignored_unapproved_receipt_count":len(receipts)-len(used),
            "qualified_receipt_count":len(used),"prior_context_unchanged":True,"measurement_reexecution":False,"acceptedClaims":0,
            "reference_approval":False,"review":result,
            "candidate_inputs_available":sorted(found)}
