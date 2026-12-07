"""R8.2 B0 historical exposure and conservative group candidate screening.
No final split clearance from metadata, no audio decoder or dispatch.
"""
import pathlib,json,collections,sys
from collections import Counter,defaultdict
import v02_local_intake as v
import v02_local_intake as intake
P=pathlib.Path
PIN="663889afb31c7bf2d8e3350562abb9daa0f9130cb9934c3ea416d813a0058c2c"
R27={
 "research-r27/real/real-r27-1/sources/manifest.json":"5908e69f41823fe18fbfcedfdca6658c996f153ac84666b1d8862b922fefae59",
 "research-r27/real/real-r27-2/sources/manifest.json":"cdcfe7c92ecb49b51ebd4a2f81912c489cdbc0e917a17703ca2a5a4fd92ea95f",
}
need=intake.need
def load_pinned(p,pin):
    raw=p.read_bytes();need(intake.digest(raw)==pin,"exposure input drift");return json.loads(raw)
def pin(h):
    return isinstance(h,str) and len(h)==64 and all(c in "0123456789abcdef" for c in h)
def source_rows(z):
    rows=[x for x in z["rows"] if x.get("disposition")=="CANDIDATE_NOT_SELECTED"]
    need(len(rows)==z["counts"]["distinct_new_content_candidates"] and len({x["source_sha256"] for x in rows})==len(rows) and all(pin(x["source_sha256"]) for x in rows),"candidate distinct scope")
    return rows
def historical(w,z):
    by={}
    def put(h,origin,m=None):
        need(pin(h),"historical identity")
        x=by.setdefault(h,dict(source_sha256=h,origins=[],metadata=None))
        if origin not in x["origins"]:x["origins"].append(origin)
        if m is not None:
            if x["metadata"] is not None:
                need(intake.title_hint(x["metadata"]["tags"])==intake.title_hint(m["tags"]),"historical title conflict")
            x["metadata"]=m
    for row in z["historical_v01"]:
        need(row["status"]=="READ_OK","V01 history")
        put(row["source_sha256"],"V01",row["metadata"])
    need(len(by)==6,"V01 six")
    for loc,h in R27.items():
        p=w.parent/loc;m=load_pinned(p,h)
        need(len(m["files"])==3,"R27 history scope")
        for x in m["files"]:
            put(x["sha256"],loc)
            # If original bytes are retained, verify exact identity before use.
            src=p.parent/x["file"]
            if src.is_file() and not src.is_symlink():
                need(src.resolve().is_relative_to(p.parent.resolve()),"historical locator scope")
                rr=intake.identity(src,x["file"])
                need(rr["status"]=="READ_OK" and rr["source_sha256"]==x["sha256"],"R27 bytes")
                put(x["sha256"],loc,rr["metadata"])
    for row in source_rows(z):
        if row["source_sha256"] in by:put(row["source_sha256"],"candidate exact history match",row["metadata"])
    return sorted(by.values(),key=lambda x:x["source_sha256"])
HIST_FILES={
 "operator/reference-preflight-204/stat.private.json":"40b73406d8466e81c0b8ae2b8b6d37692df3112ae7e5726b70bebe49f85cbb30",
 "two.private.json":"3e8e62a4809be7d11377d362f726d2dfd83d161f332c24d4a9006fc0e6bda7a4",
 "a1-owner-pilot-intake/manifest.private.json":"9a4e3036870973a565a3bcac74bfeadbe6bfde01ebfd8f3a0008595411f63f6f",
 "a1-three-intake-201/manifest.private.json":"e7eea7f12ff5d0d628b13d94bf7a747fa44a369de623373a7f5f3249eb63f19d",
}
def hints(row):
    tags=(row.get("metadata") or {}).get("tags",{})
    return {v.norm(x) for x in (tags.get("title",""),P(row.get("path","")).stem) if v.norm(x)}
def reference_history(base,prior):
    raw={n:load_pinned(base/n,h) for n,h in HIST_FILES.items()}
    rows=raw["operator/reference-preflight-204/stat.private.json"]
    byid={x["id"]:x["path"] for n in HIST_FILES if n!="operator/reference-preflight-204/stat.private.json" for x in raw[n]["audio"]}
    v.need(len(rows)==len(byid)==11 and {x["source_id"] for x in rows}==set(byid),"history eleven source mapping")
    v.need(all(pin(x["content_sha"]) for x in rows),"history content pin")
    groups=defaultdict(set)
    for r in rows:groups[r["content_sha"]].update(hints(dict(path=byid[r["source_id"]])))
    for r in prior["historical_v01"]:
        v.need(pin(r["source_sha256"]),"history V01 pin")
        groups[r["source_sha256"]].update(hints(r))
    return dict(groups)

def title(row):
    m=row.get("metadata")
    return intake.title_hint(m["tags"]) if m else ""
def groups(z,history):
    rows=source_rows(z);hset={x["source_sha256"] for x in history};ht={title(x) for x in history}-{""}
    buckets=collections.defaultdict(list);out=[]
    for row in rows:
        h=row["source_sha256"];t=title(row);tags=row["metadata"]["tags"]
        complete=bool(t and (tags.get("artist") or tags.get("album_artist")))
        # Title is a collision signal, NOT a positive work group identity.
        key=intake.digest(("title:"+t).encode()) if t else intake.digest(("unknown:"+h).encode())
        status=("EXACT_HISTORICAL_EXCLUDE" if h in hset else
                "HISTORICAL_COLLISION_DEV_OR_EXCLUDE" if t in ht else
                "METADATA_MISSING_DEV_OR_EXCLUDE" if not complete else
                "WORK_RELATION_UNVERIFIED")
        item=dict(source_sha256=h,collision_bucket=key,status=status,metadata_complete=complete,geometry=row["geometry"],holdout="NOT_CLEARED")
        out.append(item);buckets[key].append(item)
    for members in buckets.values():
        if len(members)>1:
            for item in members:
                if item["status"]=="WORK_RELATION_UNVERIFIED":item["status"]="WITHIN_POOL_COLLISION_DEV_OR_EXCLUDE"
    return sorted(out,key=lambda x:x["source_sha256"])
def report(z,history,*,history_complete=False):
    need(not history_complete,"partial inventory cannot assert complete exposure")
    rows=groups(z,history)
    out=dict(format="audio-kg-r82-b0-exposure/1",intake_sha256=PIN,history=history,rows=rows,history_scope="V01_PLUS_R27_PINNED_SUBSET_BROADER_EXPOSURE_PENDING",historical_missing_metadata=sum(not title(x) for x in history),counts=dict(collections.Counter(x["status"] for x in rows)),holdout_cleared=0,cohort="NOT_FROZEN",runtime="NOT_ADMITTED",acceptedClaims=0)
    return out
def run(w,dest):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh private root")
    z=load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",PIN)
    h=historical(w,z);out=report(z,h)
    dest.mkdir(mode=0o700);p=dest/"exposure.private.json";digest=intake.write_private(p,out)
    need(load_pinned(p,digest)==out,"exposure private readback")
    return dict(history_sources=len(h),history_without_title=out["historical_missing_metadata"],historical_manifest_count=len(R27),candidate_count=len(out["rows"]),counts=out["counts"],exposure_sha256=digest,holdout_cleared=0,cohort=out["cohort"],runtime=out["runtime"],new_audio_decodes=0,acceptedClaims=0)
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

def merged(w,dest):
    z=load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",PIN)
    prior=load_pinned(w/"v02-b0-exposure-244-46909806/exposure.private.json","fd943cbe96a2b7803f81bf4d824fe0c3c77fc95a1f64ad1e698b52b38a59bb2b")
    hist=reference_history(w.parent.parent,z)
    for r in prior["history"]:
        hist.setdefault(r["source_sha256"],set()).update(hints(r))
    gs,counts=cluster(z,hist)
    dev=dev_candidate(gs)
    need(len(gs)>60 and len(dev)==60 and len({r["group_id"] for r in dev})==60,"provisional development groups")
    out=dict(format="audio-kg-r82-b0-exposure-union/1",intake_sha256=PIN,prior_exposure_sha256="fd943cbe96a2b7803f81bf4d824fe0c3c77fc95a1f64ad1e698b52b38a59bb2b",historical_receipts=HIST_FILES,historical_content_count=len(hist),historical_hints={h:sorted(g) for h,g in hist.items()},groups=gs,counts=counts,development_provisional=[r["source_sha256"] for r in dev],iteration=[],locked_final=[],cohort="NOT_FROZEN",holdout_clearance="NOT_ASSESSED",runtime="NOT_ADMITTED",acceptedClaims=0)
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh private output")
    dest.mkdir(mode=0o700);p=dest/"exposure-union.private.json";h=v.write_private(p,out)
    need(load_pinned(p,h)==out,"private union readback")
    return dict(exposure_sha256=h,historical_content_count=len(hist),prior_historical_count=len(prior["history"]),group_count=len(gs),counts=counts,provisional_dev=60,provisional_dev_geometry=dict(Counter(r["geometry"] for r in dev)),iteration=0,locked_final=0,cohort="NOT_FROZEN",runtime="NOT_ADMITTED",acceptedClaims=0)
if __name__=="__main__":
    import sys
    w,d=map(P,sys.argv[1:]);print("R82_EXPOSURE "+json.dumps(merged(w,d),sort_keys=True),flush=True)
