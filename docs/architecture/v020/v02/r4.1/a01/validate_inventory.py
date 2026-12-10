"""A01 structural and exact local source pin validation, not qualification."""
import collections,copy,json,re,sys
from pathlib import Path
D={"REUSE","ADAPT","NEW","REJECT","DEFER","NOT_AVAILABLE"}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def pin(x):return type(x) is str and re.fullmatch("[0-9a-f]{40}",x) is not None
def validate(a,w,f,trees):
    need(a["format"]=="audio-kg-r41-a01-inventory/1","format")
    need(a["status"]=="CANDIDATE_AUDIT_NOT_QUALIFICATION","scope")
    need(pin(a["base"]) and pin(a["base_tree"]) and pin(a["historical_head"]),"base pins")
    need(a["worklist_blob"]==trees["integrated"]["docs/architecture/v020/v02/r4.1/ALGORITHM-SUPPLEMENT.json"],"worklist pin")
    need(a["frontier_blob"]==trees["integrated"]["docs/architecture/v020/v02/r4.1/FRONTIER-LANES.json"],"frontier pin")
    u=a["units"]; l=a["lanes"]; c=a["candidates"]
    need(len(u)==27 and sum(x["required"] for x in u)==22,"unit denominator")
    need(len(l)==6 and sum(x["minimum_actual"] for x in l)==4,"lane denominator")
    need([(x["id"],x["task"],x["required"],x["scope"],x["gate"],x["candidate_refs"],x["frontier_lane"]) for x in u]==[(x["id"],x["task"],x["required"],x["current"],x["gate"],x["candidates"],x["frontier_lane"]) for x in w["units"]],"frozen units")
    need([(x["id"],x["consumer"],x["priority"],x["unit_refs"],x["candidate_refs"],x["minimum_actual"],x["qualification"]) for x in l]==[(x["id"],x["consumer"],x["priority"],x["units"],x["candidates"],x["min_selected_actual"],x["qualification"]) for x in f["lanes"]],"frozen lanes")
    names={n for x in u+l for n in x["candidate_refs"]}
    need(set(c)==names,"candidate denominator")
    need(a["counts"]["candidate_occurrences"]==sum(len(x["candidate_refs"]) for x in u+l),"occurrence count")
    need(a["counts"]["unique_candidates"]==len(c),"unique count")
    for x in u:
        need(x["disposition"] in D and x["disposition"]!="NEW" and x["remaining"],"unit disposition")
        need(x["runtime_authority"] is False and x["qualification"]==("HOLD_UNTIL_FAMILY_ACTUAL_GATE" if x["required"] else "OPTIONAL_DEFERRED"),"unit authority")
        need(set(x["local_refs"])<=set(a["local"]),"unit references")
    for x in l:
        need(x["runtime_authority"] is False and x["selection"]=="F01_PENDING","lane authority")
    for name,x in c.items():
        need(x["disposition"] in D and x["disposition"]!="NEW" and bool(x["assessment"]),"candidate disposition")
        need(set(x["local_refs"])<=set(a["local"]) and set(x["upstream_refs"])<=set(a["upstream"]) and set(x["paper_refs"])<=set(a["papers"]),"candidate references")
        need(x["local_refs"] or x["upstream_refs"] or x["paper_refs"],"candidate provenance")
    for group,x in a["local"].items():
        s=x["scope"]
        need(s in trees and x["head"]==(a["base"] if s=="integrated" else a["historical_head"]),"historical scope")
        need(x["implementation"] and x["qualification"]=="INHERITED_LIMITED_OR_HISTORICAL_NOT_NEW_QUALIFICATION","local scope")
        for p in x["implementation"]+x["tests"]+x["evidence"]+x.get("extra",[]):
            need(pin(p["blob_sha"]) and trees[s].get(p["path"])==p["blob_sha"],"local blob")
    for x in a["upstream"].values():
        need(x["adoption_authority"] is False,"upstream authority")
        if "status" not in x:
            need(pin(x["head"]) and x["platform_build"]=="NOT_RUN" and x["performance"]=="NOT_RUN","upstream scope")
            for p in x["license_files"]+x["readme"]+x["interface_sources"]+x["code_samples"]:
                need(pin(p["blob_sha"]) and bool(p["path"]),"upstream source pin")
        else:need(x["status"]=="UNRESOLVED_SOURCE_READ","source hold")
    for x in a["papers"].values():
        need(x["adoption_authority"] is False and x["runtime"]=="NOT_RUN" and x["weights_license"]=="NOT_ESTABLISHED","paper authority")
    need(len(a["experience"])>=3,"experience")
    return True
def negative(a,w,f,t):
    mutations=[
        lambda z:z["units"].pop(),
        lambda z:z["lanes"][0]["candidate_refs"].pop(),
        lambda z:z["candidates"].pop(next(iter(z["candidates"]))),
        lambda z:z["units"][0].update(runtime_authority=True),
        lambda z:z["units"][0].update(disposition="NEW"),
        lambda z:z["local"]["pitch_shift"]["implementation"][0].update(blob_sha="0"*40),
        lambda z:z["local"]["historical_pitch"].update(scope="integrated"),
        lambda z:z["upstream"]["signalsmith"].update(adoption_authority=True),
        lambda z:z["lanes"][0].update(selection="SELECTED"),
        lambda z:z.update(worklist_blob="0"*40)]
    for fn in mutations:
        z=copy.deepcopy(a);fn(z)
        try:validate(z,w,f,t)
        except ValueError:continue
        raise AssertionError("negative accepted")
    return len(mutations)
if __name__=="__main__":
    a,w,f,t=[json.loads(Path(p).read_text()) for p in sys.argv[1:]]
    assert validate(a,w,f,t)
    print("coverage PASS; negative controls",negative(a,w,f,t),"/10")
