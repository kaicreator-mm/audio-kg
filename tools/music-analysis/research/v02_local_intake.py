"""R8.2 B0 local candidate identity intake (not cohort freeze or worker admission)."""
import argparse,concurrent.futures,hashlib,json,os,pathlib,subprocess,unicodedata,math
from collections import Counter
P=pathlib.Path
EXT={".mp3",".flac",".ogg",".m4a",".wav",".aac",".opus"}
SEED="R82-B0-intake-v1"
OLD={"8db8c65d6ab0da941ee0072e2a9d0599c3a1bb88464cc239d207475e0cc129e7","435c7489fef80c1482479bfbedb08463df9eebc95ba20cebfd0f49ba6908e375","ceb7ac1117dc07846cbe01ea1dad186210bfe4adb1b30888a4d6d2b31aa7f21c","d937657256bb0cda616a919a0a8ad29b7597ec1ed91e40b90a02a4dc129d6c2e","b85dd929c059f899f0ffdcc7893e905234c3ce90617c0fa3a42c02dea","06cd467b8e2f16c0661af7317e0df7d0ec0e4bc23ebd8ca3a0b11b9bf844e8e4"}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def file_sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def stamp(p):
    s=p.stat();return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKC",s).casefold() if unicodedata.category(c)[0] in ("L","M","N"))
def title_hint(tags):
    # Broad title-only collision signal, not work identity or clearance.
    return norm(tags.get("title",""))
def probe(p):
    raw=subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=sample_rate,channels,codec_name:format=duration:format_tags=title,artist,album_artist","-of","json",str(p)],timeout=12,stderr=subprocess.DEVNULL)
    j=json.loads(raw);s=j["streams"][0];d=float(j["format"]["duration"])
    need(math.isfinite(d) and d>0,"invalid metadata duration")
    return dict(rate=int(s["sample_rate"]),channels=int(s["channels"]),duration_metadata_seconds=d,codec=s["codec_name"],tags={k.lower():v for k,v in j["format"].get("tags",{}).items() if k.lower() in ("title","artist","album_artist") and isinstance(v,str)})
def scan(root,limit):
    need(root.is_dir() and not root.is_symlink() and 100<=limit<=400,"bounded intake root")
    items=[]
    for d,dirs,files in os.walk(root,followlinks=False,onerror=lambda _:need(False,"walk error")):
        dirs[:]=[x for x in dirs if not (P(d)/x).is_symlink()]
        for n in files:
            p=P(d)/n
            if p.suffix.lower() in EXT and p.is_file() and not p.is_symlink():
                rel=p.relative_to(root).as_posix()
                items.append((digest((SEED+":"+rel).encode()),rel))
    items.sort()
    need(len({r for _,r in items})==len(items),"path duplicate")
    return items[:limit],len(items),digest(canonical(items))
def identity(p,rel):
    try:
        need(p.is_file() and not p.is_symlink(),"not regular")
        before=stamp(p);h=file_sha(p);m=probe(p);need(stamp(p)==before,"source changed")
        return dict(path=rel,source_sha256=h,bytes=before[2],stamp=list(before),metadata=m,status="READ_OK")
    except (OSError,ValueError,KeyError,IndexError,TypeError,subprocess.SubprocessError):
        return dict(path=rel,status="INTAKE_FAILED")
def historical(w):
    f=w/"v01-fixed-cohort-242-18708a13/cpu-candidate.private.json"
    need(file_sha(f)=="148d49935e1d143522543a184b2e045b001b253fa2e74b4f5617e45ec72560de","historical candidate pin")
    z=json.loads(f.read_bytes());m=w/"t05-execution-7408431366/sources/manifest.json"
    paths={x["sha256"]:m.parent/x["file"] for x in json.loads(m.read_bytes())["files"]}
    paths.update({x["source_sha256"]:P(x["input_locator"]) for x in z["fresh"]})
    need(set(paths)==OLD,"historical six membership")
    rows=[identity(p,str(p)) for h,p in sorted(paths.items())]
    need({x.get("source_sha256") for x in rows}==OLD,"historical actual six identity")
    return rows
def classify(rows,history):
    hist_titles={title_hint(x["metadata"]["tags"]) for x in history if x["status"]=="READ_OK"}
    hist_titles.discard("")
    seen=set(OLD);counts=Counter();group_counts=Counter()
    for row in rows:
        if row["status"]!="READ_OK":counts["INTAKE_FAILED"]+=1;continue
        h=row["source_sha256"];m=row["metadata"];g=title_hint(m["tags"])
        if h in seen:row["disposition"]="EXACT_DUPLICATE_OR_OLD";counts[row["disposition"]]+=1;continue
        seen.add(h)
        row["geometry"]="HISTORICAL_SUPPORTED_METADATA" if m["rate"]==44100 and m["channels"]==2 and 20<=m["duration_metadata_seconds"]<=360 else "COMPATIBILITY_PREFLIGHT_REQUIRED"
        row["title_hint_sha256"]=digest(g.encode()) if g else None
        row["group_status"]="HISTORICAL_TITLE_COLLISION_DEV_OR_EXCLUDE" if g in hist_titles else "CANDIDATE_GROUP_UNVERIFIED"
        row["disposition"]="CANDIDATE_NOT_SELECTED"
        counts[row["geometry"]]+=1;counts[row["group_status"]]+=1
        if g:group_counts[g]+=1
    counts["within_pool_title_collision_groups"]=sum(n>1 for n in group_counts.values())
    counts["distinct_new_content_candidates"]=len(seen-OLD)
    return dict(counts)
def write_private(path,obj):
    raw=canonical(obj)
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return digest(raw)
def run(root,w,dest,limit):
    need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh private output")
    selected,total,pool_pin=scan(root,limit);h=historical(w)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as e:
        rows=list(e.map(lambda x:identity(root/x[1],x[1]),selected))
    counts=classify(rows,h)
    need(len(rows)==len(selected),"intake denominator")
    # Freeze the candidate input inventory only, not the eventual split. Historical
    # six is a verified subset of exposure inventory, never clearance for holdout.
    out=dict(format="audio-kg-r82-b0-intake/1",root=str(root),seed=SEED,pool_count=total,pool_sha256=pool_pin,limit=limit,rows=rows,historical_v01=h,counts=counts,history_scope="V01_SIX_ONLY_BROADER_EXPOSURE_PENDING",group_clearance="NOT_ASSESSED",cohort="NOT_FROZEN",clock="METADATA_ONLY",runtime="NOT_ADMITTED",acceptedClaims=0)
    dest.mkdir(mode=0o700);pin=write_private(dest/"intake.private.json",out)
    need(file_sha(dest/"intake.private.json")==pin and json.loads((dest/"intake.private.json").read_bytes())==out,"private readback")
    return dict(pool_count=total,probed=len(rows),historical_exact_sources=len(h),counts=counts,intake_sha256=pin,pool_sha256=pool_pin,actual_audio_decodes=0,private_paths_returned=0,cohort="NOT_FROZEN",runtime="NOT_ADMITTED",acceptedClaims=0)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("root",type=P);a.add_argument("w",type=P);a.add_argument("dest",type=P);a.add_argument("--limit",type=int,default=240)
    z=a.parse_args();print("R82_INTAKE "+json.dumps(run(z.root,z.w,z.dest,z.limit),sort_keys=True),flush=True)
