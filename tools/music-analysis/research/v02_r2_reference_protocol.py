"""R2 F01 reference method and scoped paired score gate.
A trusted independent reference controller, not the provider or implementer,
supplies frozen source/group assignments and reference/permission receipts.
No B5 reading, reference acquisition, accuracy claim or production adoption.
"""
import hashlib,json
import v02_reference_protocol as inherited
import v02_reference_score as chord
import v02_beat_reference_score as beat
def require(ok,why):
    if not ok:raise ValueError(why)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def pin(s):return isinstance(s,str) and len(s)==64 and all(c in "0123456789abcdef" for c in s)
def pinned(raw,digest):
    require(isinstance(raw,bytes) and pin(digest) and sha(raw)==digest,"exact receipt pin")
    x=json.loads(raw);require(isinstance(x,dict) and canonical(x)==raw,"canonical receipt");return x

def protocol():
    c=inherited.cards()
    require(c["planned_sources"]=={"dev":12,"iteration":8,"locked_final":8},"inherited split drift")
    require(c["metrics"]["chord"]["min_groups"]==6 and c["metrics"]["chord"]["min_evaluated_seconds"]==240
        and c["metrics"]["beat"]["min_groups"]==6 and c["metrics"]["beat"]["min_reference_events"]==120
        and c["metrics"]["beat"]["tolerance_seconds"]==0.07,"inherited metric drift")
    return {"format":"audio-kg-r2-independent-evaluation-method/1",
        "original_corpus":{"dev":60,"iteration":20,"locked_final":20,"denominator":100,
            "B4":"EXPOSED_DEVELOPMENT_ONLY","B5":"LOCKED_NO_ACCESS"},
        "inherited_protocol":c,"reference_targets":{"dev":12,"iteration":8,"locked_final":8},
        "authority":"INDEPENDENT_HUMAN_OR_QUALIFIED_EXISTING_REFERENCE_ONLY",
        "paired_scope":"same source, native clock/window, independently frozen reference, all routes; no post-output selection",
        "extension_methods":{
          "pitch":{"metrics":["voicing recall","voicing false alarm","raw pitch accuracy","octave errors","coverage/abstention"],
            "proposed_tolerance_cents":50,"grid_and_minimums":"PREREGISTER_PER_EXPERIMENT","no_interpolation_across_unvoiced":True},
          "structure":{"metrics":["one-to-one boundary precision/recall/F1","unmatched/abstained","independent recurrence-pair judgments"],
            "proposed_boundary_tolerance_seconds":2,"scope_and_minimums":"PREREGISTER_PER_EXPERIMENT","semantic_names_separate":True},
          "lyrics":{"metrics":["language-specific CER/WER","timing","abstention"],
            "normalization_and_tolerance":"PREREGISTER_PER_EXPERIMENT","lawful_reference_required":True},
          "professional_and_creative":{"metrics":["supported/contradicted/unverified","usefulness","feasibility","risk","actual consumption"],
            "subjective_separate":True,"independent_listener_and_performer_scope":"PREREGISTER_PER_EXPERIMENT"}},
        "extension_status":"METHOD_CANDIDATE_THRESHOLDS_AND_SUFFICIENCY_NOT_FROZEN",
        "engineering_metrics":["fixed denominator success/failure/not-run","source clock","seal/query/playback readback","cost","wall/RTF","resource peak","recovery","bytes"],
        "engineering_not_accuracy":True,"actual_reference_sources":0,"actual_reference_labels":0,
        "independent_accuracy":"NOT_ASSESSED","acceptedClaims":0,"dispatch_authorized":False}

def check_plan(plan_raw,plan_sha,permission_sha,resolve_permission):
    p=pinned(plan_raw,plan_sha)
    # Refuse final before asking any resolver to read restricted material.
    require(p.get("split") in ("dev","iteration"),"locked final not accessible")
    require(p.get("metric") in ("chord","beat") and p.get("format")=="audio-kg-r2-paired-score-plan/1","metric/format")
    require(p.get("protocol_sha256")==sha(canonical(protocol())),"method pin")
    r=pinned(resolve_permission(permission_sha),permission_sha)
    require(r.get("format")=="audio-kg-r2-independent-reference-permission/1"
        and r.get("plan_sha256")==plan_sha and r.get("split")==p["split"]
        and r.get("status")=="APPROVED_CURRENT" and r.get("role")=="INDEPENDENT_REFERENCE"
        and r.get("reference_origin") in ("INDEPENDENT_HUMAN","QUALIFIED_EXISTING_REFERENCE")
        and r.get("frozen_before_candidate_exposure") is True and r.get("group_isolation_verified") is True
        and r.get("rights")=="LAWFUL_PRIVATE_EVALUATION" and r.get("B5_access") is False
        and bool(r.get("authority_ref")) and bool(r.get("group_registry_sha256")) and pin(r["group_registry_sha256"]),
        "reference authority/split/rights")
    routes=p.get("routes")
    require(isinstance(routes,list) and len(routes)>=2 and all(isinstance(x,str) and x for x in routes)
        and len(set(routes))==len(routes),"paired route IDs")
    require(isinstance(p.get("route_pins"),dict) and set(p["route_pins"])==set(routes)
        and all(pin(v) for v in p["route_pins"].values()),"frozen route recipes")
    scopes=p.get("scopes");require(isinstance(scopes,list) and scopes,"predeclared support")
    seen={};sources={};groups=set();window_ids=set()
    for s in scopes:
        h,g,rate,frames,lo,hi=(s[k] for k in ("source","group","rate","frames","lo","hi"))
        require(pin(h) and isinstance(g,str) and g and g!="UNKNOWN"
            and all(type(x) is int for x in (rate,frames,lo,hi))
            and rate>0 and 0<=lo<hi<=frames and hi-lo<=20*rate,"native reference window")
        require(s.get("exposure")=="CLEARED_FOR_SPLIT" and s.get("split")==p["split"]
            and s.get("B5") is False and pin(s.get("reference_sha256")),"reference exposure/pin")
        require(isinstance(s["id"],str) and s["id"] and s["id"] not in window_ids,"window ID")
        window_ids.add(s["id"]);groups.add(g)
        require(h not in sources or sources[h]==(g,rate,frames),"source group/clock drift")
        sources[h]=(g,rate,frames)
        prev=seen.setdefault(h,[])
        require(len(prev)<3 and all(hi<=a or lo>=b for a,b in prev),"window overlap/count")
        prev.append((lo,hi))
    require(len(sources)<=inherited.SPLITS[p["split"]] and len(groups)<=inherited.SPLITS[p["split"]],"reference denominator")
    return p,r

def evaluate(*,plan_raw,plan_sha,permission_sha,resolve_permission,references,predictions):
    p,r=check_plan(plan_raw,plan_sha,permission_sha,resolve_permission)
    ids={s["id"] for s in p["scopes"]}
    require(set(references)==set(predictions)==ids,"fixed paired denominator")
    items=[]; assessed_groups=set()
    for s in p["scopes"]:
        ref=pinned(references[s["id"]],s["reference_sha256"])
        require(ref.get("format")=="audio-kg-r2-native-reference/1" and ref.get("window_id")==s["id"]
            and ref.get("source")==s["source"] and ref.get("lo")==s["lo"] and ref.get("hi")==s["hi"]
            and ref.get("rate")==s["rate"] and ref.get("metric")==p["metric"],"reference scope")
        prs=predictions[s["id"]]
        require(set(prs)==set(p["routes"]),"paired routes missing")
        vals={}
        for name,x in prs.items():
            require(x.get("source")==s["source"] and x.get("lo")==s["lo"] and x.get("hi")==s["hi"]
                and x.get("rate")==s["rate"] and x.get("route")==name and x.get("state")=="TERMINAL_CANDIDATE"
                and x.get("recipe_sha256")==p["route_pins"][name]
                and pin(x.get("artifact_sha256")) and sha(canonical(x["values"]))==x["artifact_sha256"],
                "prediction scope/digest")
            vals[name]=x["values"]
        row={k:s[k] for k in ("source","group","rate","lo","hi")}
        row.update(reference=ref["values"],predictions=vals)
        if p["metric"]=="beat":row["excluded"]=ref.get("excluded",[])
        # Count only independently assessable reference support, not merely listed groups.
        if p["metric"]=="chord":
            support=any(x["label"]!="UNASSESSABLE" for x in ref["values"])
        else:
            support=any(not any(a<=v<b for a,b in row["excluded"]) for v in ref["values"])
        if support:assessed_groups.add(s["group"])
        items.append(row)
    result=(chord if p["metric"]=="chord" else beat).paired(items)
    first=next(iter(result["routes"].values()))
    status=inherited.evidence_status(p["metric"],split=p["split"],groups=len(assessed_groups),
        evaluated_seconds=first["evaluated_seconds"] if p["metric"]=="chord" else result["evaluated_seconds"],
        reference_events=first["reference_events"] if p["metric"]=="beat" else 0,
        independent=True,frozen=True,paired=True)
    return {"format":"audio-kg-r2-paired-evaluation/1","plan_sha256":plan_sha,"permission_sha256":permission_sha,
        "scope":p["split"],"metric":p["metric"],"arithmetic":result,"assessed_groups":len(assessed_groups),"sufficiency":status,
        "independent_accuracy":"NOT_ASSESSED" if status=="NOT_ASSESSED" else "SCOPED_COMPARISON_NOT_PRODUCT_PASS",
        "adoption":"NOT_AUTHORIZED","acceptedClaims":0,"dispatch_authorized":False}
