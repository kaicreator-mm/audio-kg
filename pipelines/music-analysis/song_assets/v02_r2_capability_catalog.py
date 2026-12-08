"""Read-only R2 B01 projection of the exact inherited technical registries."""
import ast,hashlib,json,pathlib
BASE="docs/architecture/v020/"
PINS={
 "sap-v2/R82-TOOL-CAPABILITY-EVALUATIONS.json":"16f33117097683f592e19dbe3b5b47bc196a10e3",
 "sap-v2/R04-UNIFIED-TECHNICAL-INDEX.json":"b101a2783695efd35c38826816e33e8f9b0a095f",
 "v02/E08-BIDIRECTIONAL-TECHNICAL-CONSOLIDATION.json":"37b0e1609a759c7b8009e9198c536b8859fd721c",
 "v02/E09-ADAPTIVE-CANDIDATE-RECIPE.json":"905889317ceee8d0a9fae01f07d2273bda939d0b"}
# Targeted consumer map, not a claim that these producers solve these dimensions.
DIMENSIONS={
 "CQT-FIXED":("harmony",),"STFT":("harmony",),"ADAPTIVE-CQT":("harmony","rhythm"),
 "HPSS":("harmony",),"WHOLE-RECURRENCE":("structure","composition"),
 "MIX-ENERGY":("structure","production"),"RECURRENCE-SEQUENCES":("structure","composition"),
 "RECURRENCE-TEMPORAL":("structure","composition"),"LIBROSA-PULSE":("rhythm",),
 "R5-MULTIBAND-PULSE":("rhythm",),"R6-PYIN":("vocal","composition"),
 "R6-SPECTRAL-PITCH":("vocal","composition"),"R7-NOVELTY":("structure",),
 "R8-RMS":("production",),"R8-FREQWEIGHT":("production",),
 "R9-HISTOGRAM":("harmony",),"R9-TRANSITION":("harmony",),
 "R10-BAND-JS":("arrangement","production"),"R10-CEPSTRAL":("arrangement","production"),
 "R11-ALIGNMENT":("structure","production","arrangement")}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def read(root,rel,pin):
    p=root/rel
    need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),"registry path")
    b=p.read_bytes();need(blob(b)==pin,"registry pin "+rel)
    return json.loads(b)
def project(root):
    root=pathlib.Path(root)
    e,i,b,r=(read(root,BASE+p,h) for p,h in PINS.items())
    need(e["acceptedClaims"]==b["acceptedClaims"]==r["acceptedClaims"]==0 and e["independent_accuracy"]=="NOT_ASSESSED","inherited qualification")
    records={};idx=i["records"]
    for x in e["records"]:
        k=x["id"];need(k not in records and x["status"]=="LIMITED","evaluation state/id")
        tag=k.removeprefix("R82-EVAL-").removesuffix("-1")
        need(tag in DIMENSIONS,"consumer map")
        path,_,symbol=x["implementation"].partition(":")
        p=root/path;need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()),"implementation absent")
        raw=p.read_bytes();tree=ast.parse(raw)
        if symbol:need(any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name==symbol for n in tree.body),"entry absent")
        cap=x.get("linked_capability");links=[];papers=set()
        if cap:
            need(cap in idx and idx[cap]["kind"]=="CAPABILITY","capability reference")
            for ref in idx[cap].get("refs",{}).get("implementations",[]):
                q=idx[ref];need(q["kind"]=="IMPLEMENTATION","implementation kind")
                links.append({"ref":ref,"record":q})
                for ar in q.get("refs",{}).get("algorithms",[]):
                    need(idx[ar]["kind"]=="ALGORITHM","algorithm kind")
                    papers.update(idx[ar].get("refs",{}).get("papers",[]))
        need(all(y in idx and idx[y]["kind"]=="PAPER" for y in papers),"paper link")
        current=blob(raw)
        recorded=x.get("implementation_blob")
        # A current code blob is a locator only. No inheritance of runtime qualification by path.
        records[k]={"historical_evaluation":x,"current_implementation":{"path":path,"entry":symbol or None,"blob":current,"recorded_evaluation_blob":recorded,"exact_evaluation_blob_match":None if recorded is None else recorded==current},
          "technical_index_links":links,"paper_refs":sorted(papers),"paper_records":{p:idx[p] for p in sorted(papers)},
          "consumer_dimensions":list(DIMENSIONS[tag]),"input_scope":x.get("scope","UNKNOWN_SEE_HISTORICAL_OBSERVATIONS"),"output_role":x["role"],"io_contract_state":"HISTORICAL_SCOPE_NOT_RUNTIME_SCHEMA",
          "cost":x.get("cost","SEE_OBSERVATIONS_OR_UNKNOWN"),"license_state":"UNRESOLVED",
          "qualification":"HISTORICAL_LIMITED_NOT_CURRENT_PRODUCTION","independent_accuracy":"NOT_ASSESSED","dispatch_authorized":False}
    need(len(records)==20,"evaluation count")
    combinations={}
    for x in e["combinations"]:
        k=x["id"];need(k not in combinations and x["status"]=="LIMITED" and set(x["members"])<=set(records),"combination closure")
        combinations[k]=x
    need(len(combinations)==13,"combination count")
    # Verify all E08 inherited receipt blobs, not new audio replay.
    d={}
    for rel,h in b["pinned_receipts"].items():
        q=read(root,BASE+"v02/"+rel,h);d[rel]=h
    need(len(b["decisions"])==11 and len({x["id"] for x in b["decisions"]})==11,"E08 decision count")
    need(all(x.get("evidence") is None or x["evidence"] in d for x in b["decisions"]),"E08 decision evidence")
    return {"format":"audio-kg-r2-capability-view/1","pins":PINS,"records":records,"combinations":combinations,
     "technical_index_record_count":len(idx),"technical_index_roles":i["roles"],
     "operational_failures":e["operational_failures"],"r3_evaluators":e["r3_evaluators"],
     "E08":{"cohort":b["cohort"],"decisions":b["decisions"],"receipt_pins":d,"unresolved":b["unresolved"]},
     "E09_historical_recipe":r,"acceptedClaims":0,"dispatch_authorized":False}
def select(view,dimension):
    need(dimension in ("composition","harmony","rhythm","lyrics","lyric_melody","vocal","arrangement","structure","production","style","overall"),"dimension")
    rows=[{"id":k,"role":v["historical_evaluation"]["role"],"scope":v["historical_evaluation"].get("scope"),"limitations":v["historical_evaluation"]["limitations"],"qualification":v["qualification"]} for k,v in sorted(view["records"].items()) if dimension in v["consumer_dimensions"]]
    return {"dimension":dimension,"status":"LIMITED_CANDIDATES" if rows else "NO_MATCH_IN_EVALUATED_CATALOG","rows":rows,"dispatch_authorized":False}
if __name__=="__main__":
    import sys
    v=project(sys.argv[1])
    print(json.dumps({"records":len(v["records"]),"combinations":len(v["combinations"]),"technical_index_records":v["technical_index_record_count"],"E08_decisions":len(v["E08"]["decisions"]),"E08_pins":len(v["E08"]["receipt_pins"]),"historical_failures":len(v["operational_failures"]),"acceptedClaims":0},sort_keys=True))
