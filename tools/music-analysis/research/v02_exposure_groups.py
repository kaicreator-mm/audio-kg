"""B0 historical exposure evidence and conservative candidate grouping.
Metadata hints are not independent musical-work identity or holdout clearance.
"""
import pathlib,json,re,sys
from collections import Counter,defaultdict
import v02_local_intake as v
P=pathlib.Path
INTAKE_PIN="663889afb31c7bf2d8e3350562abb9daa0f9130cb9934c3ea416d813a0058c2c"
HIST_FILES={
 "operator/reference-preflight-204/stat.private.json":"40b73406d8466e81c0b8ae2b8b6d37692df3112ae7e5726b70bebe49f85cbb30",
 "two.private.json":"3e8e62a4809be7d11377d362f726d2dfd83d161f332c24d4a9006fc0e6bda7a4",
 "a1-owner-pilot-intake/manifest.private.json":"9a4e3036870973a565a3bcac74bfeadbe6bfde01ebfd8f3a0008595411f63f6f",
 "a1-three-intake-201/manifest.private.json":"e7eea7f12ff5d0d628b13d94bf7a747fa44a369de623373a7f5f3249eb63f19d",
}
def pin(x):return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) is not None
def read(p,h):
    v.need(v.file_sha(p)==h,"pinned historical receipt drift")
    return json.loads(p.read_bytes())
def hints(row):
    tags=row.get("metadata",{}).get("tags",{})
    return {v.norm(x) for x in (tags.get("title",""),P(row.get("path","")).stem) if v.norm(x)}
def historical(base,intake):
    raw={n:read(base/n,h) for n,h in HIST_FILES.items()}
    rows=raw["operator/reference-preflight-204/stat.private.json"]
    byid={x["id"]:x["path"] for n in HIST_FILES if n!="operator/reference-preflight-204/stat.private.json" for x in raw[n]["audio"]}
    v.need(len(rows)==len(byid)==11 and {x["source_id"] for x in rows}==set(byid),"history eleven source mapping")
    v.need(all(pin(x["content_sha"]) for x in rows),"history content pin")
    groups=defaultdict(set)
    for r in rows:groups[r["content_sha"]].update(hints(dict(path=byid[r["source_id"]])))
    for r in intake["historical_v01"]:
        v.need(pin(r["source_sha256"]),"history V01 pin")
        groups[r["source_sha256"]].update(hints(r))
    return dict(groups)
def cluster(intake,history):
    seen=set();rows=[]
    hist_hints=set().union(*history.values()) if history else set()
    for row in intake["rows"]:
        if row["status"]!="READ_OK" or row.get("disposition")!="CANDIDATE_NOT_SELECTED":continue
        h=row["source_sha256"]
        v.need(pin(h) and h not in seen,"unique candidate bytes")
        seen.add(h)
        row_hints=hints(row)
        rows.append(dict(source_sha256=h,geometry=row["geometry"],hints=sorted(row_hints),exact_exposure=h in history,historical_hint_collision=bool(row_hints & hist_hints),title_metadata=bool(row["metadata"]["tags"].get("title"))))
    # Connected components over exact normalized title and filename hints.
    parent=list(range(len(rows)));index={}
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i,r in enumerate(rows):
        for key in r["hints"]:
            j=index.setdefault(key,i)
            parent[find(i)]=find(j)
    groups=defaultdict(list)
    for i,r in enumerate(rows):groups[find(i)].append(r)
    out=[];counts=Counter()
    for members in groups.values():
        exposed=any(r["exact_exposure"] for r in members)
        collision=any(r["historical_hint_collision"] for r in members)
        # No metadata-based clearance. Exact historical bytes excluded; other
        # members of exposed or ambiguous groups remain dev-only candidates.
        group_id=v.digest(v.canonical(sorted(r["source_sha256"] for r in members)))
        state="EXPOSURE_LINK_OR_HINT" if exposed or collision else "UNVERIFIED_WORK_GROUP"
        for r in members:
            r["group_id"]=group_id
            r["disposition"]="EXCLUDE_EXACT_HISTORICAL" if r["exact_exposure"] else "DEV_ONLY_PENDING_WORK_GROUP_CLEARANCE"
            counts[r["disposition"]]+=1
            counts["historical_hint_matches"]+=int(r["historical_hint_collision"])
        out.append(dict(group_id=group_id,state=state,members=members))
        counts["multi_member_hint_groups"]+=int(len(members)>1)
        counts[state]+=1
    return sorted(out,key=lambda g:g["group_id"]),dict(counts)
def dev_candidate(groups,n=60):
    # Provisional dev-only shortlist, no frozen cohort or holdout. Retain common
    # geometry variants rather than selecting only easy historical geometries.
    candidates=[]
    for g in groups:
        eligible=[r for r in g["members"] if not r["exact_exposure"]]
        if eligible:
            candidates.append(min(eligible,key=lambda r:v.digest(("r82-dev-proposal:"+r["source_sha256"]).encode())))
    candidates.sort(key=lambda r:v.digest(("r82-dev-order:"+r["source_sha256"]).encode()))
    compat=[r for r in candidates if r["geometry"]=="COMPATIBILITY_PREFLIGHT_REQUIRED"]
    target=min(len(compat),max(1,round(n*len(compat)/len(candidates)))) if candidates else 0
    base=[r for r in candidates if r["geometry"]=="HISTORICAL_SUPPORTED_METADATA"]
    selected=compat[:target]+base[:n-target]
    v.need(len(selected)==n,"provisional development shortfall")
    return sorted(selected,key=lambda r:v.digest(("r82-dev-order:"+r["source_sha256"]).encode()))
def run(w,dest):
    src=w/"v02-b0-intake-244-b09fc6d2/intake.private.json"
    intake=read(src,INTAKE_PIN)
    base=w.parent.parent
    hist=historical(base,intake);groups,counts=cluster(intake,hist);dev=dev_candidate(groups)
    obj=dict(format="audio-kg-r82-b0-exposure-groups/1",intake_sha256=INTAKE_PIN,historical_receipts=HIST_FILES,historical_content_count=len(hist),historical_hints={h:sorted(g) for h,g in hist.items()},groups=groups,counts=counts,development_provisional=[r["source_sha256"] for r in dev],iteration=[],locked_final=[],cohort="NOT_FROZEN",holdout_clearance="NOT_ASSESSED",runtime="NOT_ADMITTED",acceptedClaims=0)
    v.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh private scope")
    dest.mkdir(mode=0o700);p=dest/"exposure-groups.private.json";h=v.write_private(p,obj)
    v.need(read(p,h)==obj,"private group readback")
    return dict(exposure_sha256=h,historical_content_count=len(hist),historical_reference_contents=11,historical_v01_contents=6,groups=len(groups),counts=counts,provisional_dev=len(dev),provisional_dev_geometry=dict(Counter(r["geometry"] for r in dev)),iteration=0,locked_final=0,cohort="NOT_FROZEN",holdout_clearance="NOT_ASSESSED",runtime="NOT_ADMITTED",acceptedClaims=0)
if __name__=="__main__":
    print("R82_EXPOSURE "+json.dumps(run(P(sys.argv[1]),P(sys.argv[2])),sort_keys=True),flush=True)
