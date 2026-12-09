"""R2 A02: fail-closed source and pre-authorized cumulative batch budget checks.

Pure validation, not a permission issuer, upload, provider client, or atomic
attempt reservation. The controller must resolve current authoritative receipts
and serialize actual attempts (A03/C04); caller-provided assertions are not grants.
"""
import hashlib
import json

ROLES={"primary","baseline","challenger","supplement","revalidation"}
TERMINALS={"SUCCESS","FAILED","TIMEOUT","BLOCKED_AFTER_START","IN_FLIGHT"}
PURPOSE="PRIVATE_MUSIC_ANALYSIS_AND_PIPELINE_EVALUATION"
CHANNEL="USER_GEMINI_WEB_DRIVE"
def require(ok,why):
    if not ok: raise ValueError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
def hexn(x,n):return isinstance(x,str) and len(x)==n and all(c in "0123456789abcdef" for c in x)
def integer(x,minimum=0):return type(x) is int and x>=minimum

def match_source(expected,observed):
    """Metadata association to pinned local bytes, not rehash of remote content."""
    require(isinstance(expected.get("drive_id"),str) and bool(expected["drive_id"]) and expected["drive_id"]==observed.get("id"),"Drive object identity")
    require(integer(expected.get("bytes"),1) and integer(observed.get("bytes"),1) and expected["bytes"]==observed["bytes"],"source size")
    require(hexn(expected.get("sha256"),64) and hexn(expected.get("md5"),32),"local source hash")
    md5=observed.get("md5"); remote=observed.get("sha256")
    if md5 is not None:require(hexn(md5,32) and md5==expected["md5"],"Drive MD5 mismatch")
    if remote is not None:
        require(hexn(remote,64) and remote==expected["sha256"],"Drive SHA256 mismatch")
        method="DRIVE_SHA256_AND_SIZE"
    else:
        require(md5==expected["md5"],"Drive hash missing")
        method="DRIVE_MD5_SIZE_LOCAL_SHA256_ASSOCIATION"
    return {"association":method,"local_sha256":expected["sha256"],"bytes":expected["bytes"],
            "drive_sha256":remote if remote is not None else "UNKNOWN","dispatch_authorized":False}

def _pinned(raw,digest):
    require(isinstance(raw,bytes) and hexn(digest,64) and sha(raw)==digest,"receipt pin")
    obj=json.loads(raw)
    require(isinstance(obj,dict) and canonical(obj)==raw,"canonical receipt")
    return obj

def check_batch(plan_raw,*,plan_sha256,approved_permission_sha256,resolve_permission,
                observed_sources,attempt_ledger,proposed_ids,phase):
    """Check a current, externally approved exact plan and cumulative ledger.
    resolve_permission is an authority-owned resolver, not a user/provider input.
    No attempt is made or reserved. Ledger must include every prior started attempt.
    """
    plan=_pinned(plan_raw,plan_sha256)
    receipt=_pinned(resolve_permission(approved_permission_sha256),approved_permission_sha256)
    require(receipt.get("format")=="audio-kg-r2-batch-permission/1" and receipt.get("plan_sha256")==plan_sha256
            and receipt.get("status")=="APPROVED_CURRENT" and receipt.get("purpose")==PURPOSE
            and receipt.get("channel")==CHANNEL and bool(receipt.get("authority_ref"))
            and receipt.get("retention")==plan.get("retention") and bool(plan.get("retention"))
            and receipt.get("cost_policy")==plan.get("cost_policy")
            and receipt.get("training") is False and receipt.get("publication") is False
            and receipt.get("canonical_import") is False,"permission scope")
    require(plan.get("format")=="audio-kg-r2-batch-plan/1" and plan.get("channel")==CHANNEL
            and plan.get("purpose")==PURPOSE and plan.get("batch") in ("E08","E09","E10"),"batch plan")
    require(plan.get("cost_policy") in ("UNKNOWN_EXPLICITLY_ACCEPTED","FIXED_APPROVED_LIMIT"),"cost policy")
    if plan["cost_policy"]=="FIXED_APPROVED_LIMIT":
        require(integer(plan.get("cost_limit_minor")) and receipt.get("cost_limit_minor")==plan["cost_limit_minor"]
                and isinstance(plan.get("currency"),str) and len(plan["currency"])==3
                and receipt.get("currency")==plan["currency"],"cost limit")
    else:
        require(plan.get("cost_limit_minor") is None,"unknown cost cannot be fabricated")
    members=plan["members"]; canary=plan["canary_ordinals"]
    require(isinstance(members,list) and len(members)==20 and
            all(integer(x.get("ordinal"),1) for x in members) and {x["ordinal"] for x in members}==set(range(1,21)),"fixed twenty")
    by={x["ordinal"]:x for x in members}
    valid={x["ordinal"] for x in members if x.get("state")=="VALID"}
    require(all(x.get("state") in ("VALID","FAILED_RETAINED") for x in members),"member state")
    sources=[by[k]["source"] for k in valid]
    require(all(hexn(x.get("sha256"),64) and isinstance(x.get("drive_id"),str) and x["drive_id"] for x in sources)
            and len({x["sha256"] for x in sources})==len(sources)
            and len({x["drive_id"] for x in sources})==len(sources),"distinct valid sources")
    require(isinstance(canary,list) and len(canary)==len(set(canary)) and set(canary)<=valid,"canary membership")
    require((plan["batch"]=="E08" and len(canary)==5) or (plan["batch"]!="E08" and not canary),"canary count")
    require(phase in ("CANARY","REMAINDER","FULL") and
            ((plan["batch"]=="E08" and phase in ("CANARY","REMAINDER")) or
             (plan["batch"]!="E08" and phase=="FULL")),"batch phase")
    attempts=plan["attempts"]; maximum=plan["max_attempts"]
    require(integer(maximum,1) and isinstance(attempts,list) and len(attempts)<=maximum and
            receipt.get("max_attempts")==maximum,"cumulative attempt budget")
    ids={}; primary=set(); supplement=set()
    for a in attempts:
        key=a.get("id");ord=a.get("ordinal");role=a.get("role");rnd=a.get("round")
        require(isinstance(key,str) and bool(key) and key not in ids and ord in valid and role in ROLES and integer(rnd,1),"attempt plan")
        if role=="primary":
            require(ord not in primary,"duplicate primary");primary.add(ord)
        if role=="supplement":
            require((ord,rnd) not in supplement,"supplement limit");supplement.add((ord,rnd))
        ids[key]=a
    require(primary==valid,"missing primary plan")
    fixed=plan["cost_policy"]=="FIXED_APPROVED_LIMIT"
    if fixed:
        require(all(integer(a.get("reserved_cost_minor")) for a in attempts) and sum(a["reserved_cost_minor"] for a in attempts)<=plan["cost_limit_minor"],"reserved cost budget")
    consumed=set(); finished=set(); spent=0
    for a in attempt_ledger:
        key=a.get("id")
        require(key in ids and key not in consumed and a.get("state") in TERMINALS and
                a.get("plan_sha256")==plan_sha256,"ledger drift")
        consumed.add(key)
        if a["state"]!="IN_FLIGHT":finished.add(key)
        if fixed:
            cost=a.get("actual_cost_minor")
            if a["state"]=="IN_FLIGHT":cost=ids[key]["reserved_cost_minor"]
            require(integer(cost) and cost<=ids[key]["reserved_cost_minor"],"actual cost unbounded or unknown")
            spent+=cost
    require(isinstance(proposed_ids,list) and len(proposed_ids)==len(set(proposed_ids)) and
            not consumed.intersection(proposed_ids) and set(proposed_ids)<=set(ids),"duplicate or unauthorized attempt")
    require(len(consumed)+len(proposed_ids)<=maximum,"cumulative attempt limit")
    allowed=set(canary) if phase=="CANARY" else valid-set(canary) if phase=="REMAINDER" else valid
    if phase=="REMAINDER":
        require(all(a["id"] in finished for a in attempts if a["ordinal"] in canary and a["role"]=="primary"),"canary primary incomplete")
    if fixed:
        require(spent+sum(ids[k]["reserved_cost_minor"] for k in proposed_ids)<=plan["cost_limit_minor"],"cumulative cost budget")
    checked={}
    for key in proposed_ids:
        ordinal=ids[key]["ordinal"]
        require(ordinal in allowed,"phase membership")
        if ordinal not in checked:
            require(ordinal in observed_sources,"source not read back")
            checked[ordinal]=match_source(by[ordinal]["source"],observed_sources[ordinal])
    return {"format":"audio-kg-r2-admission-check/1","plan_sha256":plan_sha256,"batch":plan["batch"],
            "fixed_denominator":20,"phase":phase,"consumed":len(consumed),"proposed":len(proposed_ids),
            "remaining_after_proposal":maximum-len(consumed)-len(proposed_ids),"source_matches":checked,
            "cost_policy":plan["cost_policy"],"spent_or_reserved_cost_minor":spent if fixed else "UNKNOWN","dispatch_authorized":False,"acceptedClaims":0}
