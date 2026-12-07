"""R8.2 B0 historical exposure and conservative group candidate screening.
No final split clearance from metadata, no audio decoder or dispatch.
"""
import pathlib,json,collections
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
if __name__=="__main__":
    import sys
    w,d=map(P,sys.argv[1:]);print("R82_EXPOSURE "+json.dumps(run(w,d),sort_keys=True),flush=True)
