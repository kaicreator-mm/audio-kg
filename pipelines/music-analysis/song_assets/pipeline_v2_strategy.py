"""P01 finite choice contract, not runtime scheduler or budget ledger.

A production intent remains immutable. P09 must transact actual choices and
attempts with the existing ledger, and resolve the authoritative current head.
These pure checks cannot prove a caller supplied all prior attempts.
"""
import hashlib
import json
import pipeline_v2_intent as p
import pipeline_v2_qualification as q
import sap_v2_contract as c

FORMAT="audio-kg-strategy-envelope/1"
CHOICE="audio-kg-strategy-choice/1"
COSTS=("cpu_seconds","gpu_seconds","storage_bytes","provider_calls")
ADAPTIVE=("demucs","mix_cpu","stem_cpu")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def cost(v):
    c.need(isinstance(v,dict) and set(v)==set(COSTS) and
           all(type(x) is int and x>=0 for x in v.values()) and any(v.values()),"choice cost bound")
    return v

def freeze(data, expected_intent_sha, policy_sha, clock, routes, *, read_blob, qualify):
    """Freeze finite local-stage options against a separately authorized base.
    prepare/semantic/local_asr remain static; no new provider call authority.
    """
    base=q.pinned_object(data,expected_intent_sha);p.load_intent(data)
    c.clock_check(clock)
    c.need(callable(read_blob) and callable(qualify) and c.pin(policy_sha),"strategy authority")
    policy=read_blob(policy_sha)
    c.need(isinstance(policy,bytes) and sha(policy)==policy_sha,"strategy policy pin")
    c.need(isinstance(routes,dict) and routes and set(routes)<=set(ADAPTIVE)&set(base["stages"]),"strategy stage scope")
    limits={k:base["budgets"][k] for k in COSTS}
    for stage,rows in routes.items():
        c.need(isinstance(rows,list) and 1<=len(rows)<=3,"bounded routes")
        seen=set()
        for row in rows:
            c.need(set(row)=={"recipe_sha256","decision_sha256","cost"},"route fields")
            recipe,decision=row["recipe_sha256"],row["decision_sha256"]
            c.need(c.pin(recipe) and c.pin(decision) and recipe not in seen,"route identity")
            seen.add(recipe);v=cost(row["cost"])
            c.need(v["provider_calls"]==0 and all(v[k]<=limits[k] for k in COSTS),"route budget")
            c.need(qualify(stage,recipe,decision) is True,"unqualified route")
        c.need(rows[0]["recipe_sha256"]==base["recipes"][stage] and
               rows[0]["decision_sha256"]==base["decisions"][stage],"baseline route")
    return c.canonical(dict(format=FORMAT,intent_sha256=expected_intent_sha,
        source_sha256=base["source"]["content_sha256"],policy_sha256=policy_sha,
        clock=clock,routes=routes,limits=limits))

def scope_check(scope,clock):
    c.need(isinstance(scope,dict) and set(scope)=={"track","start_frame","end_frame"} and
           scope["track"] in ("mix","vocals","bass","drums","other"),"choice scope")
    c.need(scope["end_frame"] is not None,"bounded choice interval")
    c.bounds(scope["start_frame"],scope["end_frame"],clock)

def select(envelope, envelope_sha, data, expected_intent_sha, prior, current_head,
           stage, recipe_sha, scope, evidence, *, read_blob, qualify, verify_head, verify_choice):
    """Build a choice with conservative reserved costs; prior is complete chain
    per external head authority. Default max two choices per stage per song
    (one primary + one supplement, not reset for intervals or retries).
    verify_choice validates current decision evidence, actual scope and trigger;
    also authenticates past choices/outcomes. Actual atomic reservation is P09.
    """
    env=q.pinned_object(envelope,envelope_sha)
    c.need(env.get("format")==FORMAT and freeze(data,expected_intent_sha,env["policy_sha256"],
        env["clock"],env["routes"],read_blob=read_blob,qualify=qualify)==envelope,"strategy drift")
    c.need(callable(verify_head) and callable(verify_choice) and
           verify_head(envelope_sha,current_head) is True,"current choice head")
    c.need(isinstance(prior,list) and len(prior)<=2*len(env["routes"]),"choice chain bound")
    totals=dict.fromkeys(COSTS,0);counts={};last={};head=None
    def validate(row):
        nonlocal head
        st=row["stage"]
        c.need(st in env["routes"] and row["strategy_sha256"]==envelope_sha and
               row["intent_sha256"]==expected_intent_sha and row["source_sha256"]==env["source_sha256"] and
               row["previous_sha256"]==head,"choice lineage")
        scope_check(row["scope"],env["clock"])
        choices=[v for v in env["routes"][st] if v["recipe_sha256"]==row["recipe_sha256"]]
        c.need(len(choices)==1 and row["decision_sha256"]==choices[0]["decision_sha256"] and
               row["reserved"]==choices[0]["cost"],"choice route")
        count=counts.get(st,0)
        c.need(count<2 and row["ordinal"]==count+1,"supplement bound")
        if count:
            c.need(row["recipe_sha256"]!=last[st],"duplicate supplement recipe")
        ev=row["evidence_sha256"]
        c.need(isinstance(ev,list) and 1<=len(ev)<=16 and len(set(ev))==len(ev),"choice evidence scope")
        for pin in ev:
            raw=read_blob(pin)
            c.need(c.pin(pin) and isinstance(raw,bytes) and sha(raw)==pin,"choice evidence pin")
        c.need(verify_choice(row) is True,"choice evidence authority")
        for k in COSTS:
            totals[k]+=row["reserved"][k]
            c.need(totals[k]<=env["limits"][k],"aggregate strategy budget")
        counts[st]=count+1;last[st]=row["recipe_sha256"]
        head=sha(c.canonical(row))
    for raw in prior:
        row=json.loads(raw)
        c.need(row.get("format")==CHOICE and c.canonical(row)==raw,"prior choice bytes")
        validate(row)
    c.need(head==current_head,"choice head mismatch")
    c.need(stage in env["routes"],"unknown strategy stage")
    allowed=[x for x in env["routes"][stage] if x["recipe_sha256"]==recipe_sha]
    c.need(len(allowed)==1,"unlisted recipe")
    row=dict(format=CHOICE,strategy_sha256=envelope_sha,intent_sha256=expected_intent_sha,
        source_sha256=env["source_sha256"],stage=stage,recipe_sha256=recipe_sha,
        decision_sha256=allowed[0]["decision_sha256"],scope=scope,evidence_sha256=evidence,
        previous_sha256=head,ordinal=counts.get(stage,0)+1,reserved=allowed[0]["cost"])
    validate(row)
    return c.canonical(row)


# R3.1 local professional supplement; separate from production choice ledger.
# Never expands ADAPTIVE or grants execution/dispatch authority.
def professional_candidate(*,source_sha256,parent_sha256,role_receipt_sha256,requested,role_bytes,budget):
    c.need(all(c.pin(x) for x in (source_sha256,parent_sha256,role_receipt_sha256)) and type(requested) is bool,"professional input identity")
    c.need(set(budget)=={"input_bytes","output_bytes","wall_seconds","address_bytes"} and all(type(v) is int and v>=0 for v in budget.values()),"professional budget")
    c.need(isinstance(role_bytes,list) and len(role_bytes)<=8 and all(type(x) is int and x>0 for x in role_bytes),"professional role geometry")
    state="NO_CHANGE";reason="NOT_REQUESTED"
    if requested:
        if len(role_bytes)!=4:reason="MISSING_ROLE_INPUT"
        elif sum(role_bytes)>budget["input_bytes"] or not 1<=budget["wall_seconds"]<=30 or not 64*1024**2<=budget["address_bytes"]<=4*1024**3 or not 4096<=budget["output_bytes"]<=512*1024:reason="BUDGET_UNAVAILABLE"
        else:state="LOCAL_CANDIDATE";reason="EXPLICIT_PROFESSIONAL_CONSUMER_NEED"
    return {"format":"audio-kg-r31-professional-candidate-plan/1","source_sha256":source_sha256,"parent_sha256":parent_sha256,"role_receipt_sha256":role_receipt_sha256,"requested":requested,"role_bytes":role_bytes,"budget":budget,"state":state,"reason":reason,"fallback":"RETAIN_ORIGINAL_EVIDENCE","dispatch_authorized":False,"production_adoption":False,"acceptedClaims":0}
