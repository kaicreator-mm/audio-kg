"""F01 structural and immutable-source selection validation, not runtime authority."""
import copy,json,re,sys,hashlib
from pathlib import Path
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha1(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def validate(s,inventory_raw,frontier_raw):
    a=json.loads(inventory_raw);f=json.loads(frontier_raw)
    need(s["format"]=="audio-kg-r41-frontier-selection/1" and s["status"]=="CONDITIONAL_METHOD_SELECTION_ONLY","scope")
    need(s["inventory_blob"]==sha1(inventory_raw) and s["frontier_blob"]==sha1(frontier_raw),"source pin")
    need(s["base"]=="9b3d99af8e3005918cc12e1b5a72ed8679691bad" and s["base_tree"]=="e32607004545efcf3daa7738826f022df5c03c36","base")
    auth=s["authority"]
    need(auth==dict(source_rights="NONE_NEW",runtime_authority=False,training=False,model_acquisition=False,data_acquisition=False,gpu=False,publication=False,B5="CLOSED",A04="HOLD",F12="NOT_ADMITTED",native_slice="REQUIRED_BEFORE_DISPATCH"),"authority")
    ls=s["lanes"]
    need(len(ls)==6 and [(r["id"],r["consumer"],r["mandatory"]) for r in ls]==[(r["id"],r["consumer"],bool(r["min_selected_actual"])) for r in f["lanes"]],"lane denominator")
    need(sum(r["mandatory"] for r in ls)==4,"mandatory")
    methods=set()
    for r,l in zip(ls,f["lanes"]):
        need(r["candidate_dispositions"].keys()==set(l["candidates"]),"candidate denominator")
        for name,x in r["candidate_dispositions"].items():
            need(name in a["candidates"] and x["a01_disposition"]==a["candidates"][name]["disposition"],"A01 lineage")
            need(x["decision"] in ("CONDITIONAL_KEY_METHOD","HOLD","MATURE_COMPARATOR","DEFER"),"candidate disposition")
        for field,group in (("paper_refs","papers"),("upstream_refs","upstream"),("local_refs","local")):
            need(set(r[field])<=set(a[group]),"source reference")
        need(set(r.get("paper_delta_refs",[]))<=set(s["paper_delta"]),"paper delta refs")
        need(r["runtime_authority"] is False and r["T3"]=="NOT_RUN" and r["T4"]=="NOT_RUN" and r["T5"]=="NOT_QUALIFIED","promotion")
        need(r["hold"] and r["implementation_status"]=="HOLD_PENDING_ADMISSION","hold")
        if r["mandatory"]:
            need(r["mode"]=="INDEPENDENT_KEY_METHOD_ADAPTATION" and r["selected_candidate"] in l["candidates"],"mandatory selected")
            need(r["candidate_dispositions"][r["selected_candidate"]]["decision"]=="CONDITIONAL_KEY_METHOD","selection consistency")
            need(sum(x["decision"]=="CONDITIONAL_KEY_METHOD" for x in r["candidate_dispositions"].values())==1,"one method")
            need(r["method_id"] not in methods and r["method_id"]==r["id"]+"-M01","method identity");methods.add(r["method_id"])
            need(all(r[k] for k in ("method","novelty","inputs","outputs","paper_evidence","risk")),"method content")
            need(r["paper_refs"] or r.get("paper_delta_refs"),"paper evidence")
            need(len(r["baseline"])>=3 and len(r["evaluation"])>=3,"paired evaluation")
            b=r["resource"];need(type(b["gpu_bytes"]) is int and b["gpu_bytes"]==0,"gpu")
            need(all(type(b[k]) is int and b[k]>0 for k in ("cpu_threads","memory_mib","seconds_per_clip_max","clip_seconds_max")) and b["cpu_threads"]<=2 and b["memory_mib"]<=1024 and b["seconds_per_clip_max"]<=120 and b["clip_seconds_max"]<=30,"budget")
            need(r["author_reproduction"]=="NOT_CLAIMED" and r["new_external_code"]=="NOT_ADMITTED" and r["weights"]=="NONE_REQUIRED_BY_PROPOSED_KEY_METHOD" and r["data_rights"]=="HOLD_ACTUAL_MATERIAL","scope distinction")
        else:
            need(r["mode"]=="DEFER" and r["selected_candidate"] is None and r["reason"] and r["reopen"],"optional scope")
            need(all(x["decision"]=="DEFER" for x in r["candidate_dispositions"].values()),"optional selection")
    for p in s["paper_delta"].values():
        need(p["candidate"] in a["candidates"] and p["url"].startswith("https://arxiv.org/") and p["version"] and p["evidence"],"paper delta")
    need(len(methods)==4 and s["counts"]["conditional_methods"]==4 and s["counts"]["T3_actual"]==0 and s["counts"]["T4_actual"]==0 and s["counts"]["qualified"]==0,"counts")
    need(s["counts"]["candidate_occurrences"]==sum(len(r["candidates"]) for r in f["lanes"]),"occurrences")
    need(len(s["experience"])>=4,"experience")
    return True
def negatives(s,a,f):
    ms=[
        lambda x:x["lanes"].pop(),
        lambda x:x["lanes"][0].update(selected_candidate=None),
        lambda x:x["lanes"][1].update(T3="PASS"),
        lambda x:x["lanes"][0].update(author_reproduction="REPRODUCED"),
        lambda x:x["authority"].update(runtime_authority=True),
        lambda x:x["authority"].update(A04="PASS"),
        lambda x:x["lanes"][3]["resource"].update(gpu_bytes=1),
        lambda x:x["lanes"][3]["resource"].update(max_inner_iterations=0,seconds_per_clip_max=121),
        lambda x:x["lanes"][4]["baseline"].clear(),
        lambda x:x["lanes"][2].update(selected_candidate="transient-aware phase vocoder"),
        lambda x:x["inventory_blob"].__class__, # replaced below
        lambda x:x["lanes"][3]["paper_delta_refs"].append("missing"),
        lambda x:x["lanes"][0]["candidate_dispositions"].pop(next(iter(x["lanes"][0]["candidate_dispositions"]))),
        lambda x:x["counts"].update(T4_actual=4),
    ]
    ms[10]=lambda x:x.update(inventory_blob="0"*40)
    for i,mutate in enumerate(ms):
        v=copy.deepcopy(s);mutate(v)
        try:validate(v,a,f)
        except ValueError:continue
        raise AssertionError(f"negative {i} accepted")
    return len(ms)
if __name__=="__main__":
    s=json.loads(Path(sys.argv[1]).read_bytes());a=Path(sys.argv[2]).read_bytes();f=Path(sys.argv[3]).read_bytes()
    assert validate(s,a,f)
    print("F01 selection coverage PASS; negative controls",negatives(s,a,f))
