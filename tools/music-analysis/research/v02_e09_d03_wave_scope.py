import json
import v02_durable_job as j
def check_members(members,valid,attempted):
    j.need(type(members) is list and 1<=len(members)<=2 and all(type(n) is int for n in members) and len(set(members))==len(members) and set(members)<=set(valid) and not set(members)&set(attempted),"fixed wave membership")
def read_descriptor(path,expected):
    raw=path.read_bytes()
    j.need(j.sha(raw)==expected,"descriptor pin")
    z=json.loads(raw);j.need(j.canonical(z)==raw and z["format"]=="audio-kg-e09-d03-wave-descriptor/1" and z["acceptedClaims"]==0 and z["batch"]=="E09" and z["execution_authorized"] is True,"descriptor scope")
    return z

def recovery_policy(members, valid, prior, recovery):
    """A fresh, separately admitted single-member recovery; never a retry of DONE."""
    if recovery is None:
        check_members(members, valid, prior)
        return 450, 600, 2
    j.need(type(recovery) is dict and set(recovery)=={"ordinal","terminal_sha256","plan_sha256","head","model_seconds","wall_seconds"}, "recovery contract")
    n=recovery["ordinal"]
    j.need(type(n) is int and members==[n] and n in valid and n in prior, "single failed member")
    row=prior[n]
    j.need(row["state"]=="FAILED" and row["worker_exit"]==1 and row["validator_exit"] is None
           and row["terminal_sha256"]==recovery["terminal_sha256"] and row["plan_sha256"]==recovery["plan_sha256"],"exact failed predecessor")
    j.need(j.PIN.fullmatch(recovery["terminal_sha256"]) and j.PIN.fullmatch(recovery["plan_sha256"]) and len(recovery["head"])==40 and all(x in "0123456789abcdef" for x in recovery["head"]), "recovery pins")
    j.need(type(recovery["model_seconds"]) is int and type(recovery["wall_seconds"]) is int
           and recovery["model_seconds"]==720 and recovery["wall_seconds"]==1080, "bounded recovery budget")
    return 720,1080,1

def model_seconds(request, admission):
    budget=admission.get("recovery_budget")
    j.need(request.get("recovery_budget")==budget,"recovery budget binding")
    if budget is None:
        return 450
    j.need(type(budget) is dict and budget.get("ordinal")==request["ordinal"] and admission["members"]==[request["ordinal"]]
           and budget.get("model_seconds")==720 and budget.get("wall_seconds")==1080
           and j.PIN.fullmatch(budget["terminal_sha256"]) and j.PIN.fullmatch(budget["plan_sha256"]), "recovery worker scope")
    return 720
