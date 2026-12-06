"""SAP v1 T01 packaging core. No model execution, approval, or producer replacement.

Call with a private staging directory containing actual artifacts and a logical
descriptor + index summaries. Validate before publishing. Actual provider
attestation and semantic review adapters are separate, fail-closed here.
"""
import hashlib
import json
import os
import pathlib
import re
import sqlite3
from fractions import Fraction
from urllib.parse import quote

import numpy as np
import soundfile as sf
from jsonschema import Draft202012Validator

P = pathlib.Path
TABLES = {"package":"singleton","rights":"usage","component":"key","provenance":"id",
          "artifact":"id","component_artifact":"component_key,artifact_id","part":"id"}
ENTRIES = {"manifest.sqlite","manifest.md","seal.json"}
COMPONENTS = "metadata stems acoustic rhythm harmony melody lyrics timbre expression structure arrangement production semantic embeddings intervals evidence".split()
USAGES = "analysis reference_generation voice_use training publication derivative_creation external_processing".split()
TRACKS = {"vocals","bass","drums","other"}
HEX = re.compile(r"[0-9a-f]{64}")
PROFILES = {
 "analysis":{"metadata":["metadata.json","quality.json"],"acoustic":["features/acoustic.npz"],
             "rhythm":["events/beats.jsonl"],"harmony":["events/chords.jsonl"],
             "structure":["events/sections.jsonl"],"production":["quality.json"],
             "melody":["features/pitch.npz"],"lyrics":["events/lyrics.jsonl"],
             "arrangement":["events/activity.jsonl"],"evidence":["evidence/stage-links.json"]},
}
PROFILES["generation-assets"] = dict(PROFILES["analysis"], stems=["audio/"+t for t in sorted(TRACKS)],
    timbre=["features/timbre.npz"], melody=["features/pitch.npz","events/notes.jsonl"],
    intervals=["assets/intervals.jsonl"],semantic=["evidence/song-review.json","evidence/creative-adaptation.json"])
def need(ok,msg):
    if not ok: raise ValueError(msg)
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
def digest(x): return hashlib.sha256(x).hexdigest()
def file_sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()
def pin(x): return isinstance(x,str) and HEX.fullmatch(x) is not None
def read_json(p):
    def pairs(xs):
        d={}
        for k,v in xs:
            need(k not in d,"duplicate JSON key");d[k]=v
        return d
    return json.loads(p.read_text(encoding="utf-8"),object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
def jsonbytes(x): return canonical(x).decode("utf-8")
def put_json(p,x):
    with p.open("xb") as f:f.write(canonical(x))
def safe(root,rel):
    need(isinstance(rel,str) and "\\" not in rel and not rel.startswith("/") and
         all(v not in ("",".","..") for v in rel.split("/")),"unsafe path")
    p=root
    for v in rel.split("/"):
        p=p/v
        need(not p.is_symlink(),"symlink")
    need(p.is_file(),"missing artifact")
    return p
def inventory(root):
    result=set()
    for p in root.rglob("*"):
        need(not p.is_symlink(),"symlink in package")
        if p.is_file():result.add(p.relative_to(root).as_posix())
        else:need(p.is_dir(),"special file")
    return result
def mapped(n,R,S):
    need(type(n) is int and n>=0 and R>0 and S>0,"clock")
    return round(Fraction(n*S,R))
def interval(a,b,N):
    need(type(a) is int and 0<=a<N and (b is None or type(b) is int and a<b<=N),"interval bounds")
def map_interval(a,b,N,R,S,M):
    interval(a,b,N);need(b is not None,"interval required")
    x,y=mapped(a,R,S),mapped(b,R,S)
    need(0<=x<y<=M,"collapsed or outside stored interval")
    return x,y
def validate_wave(p,w,N,R):
    i=sf.info(str(p))
    need((i.samplerate,i.channels,i.frames)==(w["sample_rate_hz"],w["channels"],w["frame_count"]),"wave header")
    need({"PCM_16":"PCM_S16","PCM_24":"PCM_S24","PCM_32":"PCM_S32","FLOAT":"PCM_F32"}.get(i.subtype)==w["encoding"],"wave encoding")
    need(i.format==("FLAC" if p.suffix==".flac" else "WAV"),"wave container")
    if w["mapping"]=="ALIGNED_FULL":need(i.frames==mapped(N,R,i.samplerate),"full alignment length")
    # Header is insufficient: read all samples and check actual decoded length.
    count=0
    with sf.SoundFile(str(p)) as f:
        for x in f.blocks(blocksize=65536,dtype="float32",always_2d=True):
            need(np.isfinite(x).all(),"nonfinite waveform");count+=len(x)
    need(count==i.frames,"decoded frame count")
def validator(contract,n):
    s=read_json(contract/n);Draft202012Validator.check_schema(s);return Draft202012Validator(s)
def load_plan(root,desc,contract):
    path=safe(root,"evidence/build-plan.json");p=read_json(path)
    need(path.read_bytes()==canonical(p) and file_sha(path)==desc["build"]["plan_sha256"],"plan bytes")
    need(p.get("format")=="audio-kg-sap-plan/1" and p.get("canonicalizer")=="python-json-sorted-v1","plan format")
    need(p.get("source")==desc["source"] and p.get("timeline")==desc["timeline"],"plan source/timeline")
    need(p.get("producer_head")==desc["build"]["producer_head"] and p.get("producer_manifest_sha256")==desc["build"]["producer_manifest_sha256"],"plan producer")
    profile=p.get("profile");need(isinstance(profile,dict) and profile.get("name") in PROFILES,"profile")
    need(profile.get("required")==PROFILES[profile["name"]] and digest(canonical(profile))==desc["build"]["profile_sha256"],"profile predicates pin")
    need(profile.get("retention")==("FULL_ALIGNED_STEMS" if profile["name"]=="generation-assets" else "REFERENCE_ONLY"),"retention profile")
    for key in ("methods","input_pins","budgets"):
        need(isinstance(p.get(key),dict),"plan "+key)
    expected={n:file_sha(contract/n) for n in ("manifest-index.sql","manifest.schema.json","records.schema.json","song-review.schema.json","creative-adaptation.schema.json")}
    need(p.get("contract_pins")==expected and p.get("renderer")=="sap-md/1","contract/renderer pin")
    return p
def verify_permission(desc,receipt_resolver=None):
    # T01 does not authenticate real-world rights; explicitly injected external
    # resolver must check scope/use/source and receipt authenticity, not hash alone.
    for use,grant in desc["rights"].items():
        if grant["status"]=="PERMITTED":
            need(receipt_resolver is not None and receipt_resolver(desc["source"]["content_sha256"],use,grant["receipt_sha256"]) is True,"unresolved permission receipt")
def validate(root,desc,summaries,parts,contract,receipt_resolver=None,*,source_path=None,stage_resolver=None,source_clock=None,semantic_resolver=None,alignment_resolver=None):
    validator(contract,"manifest.schema.json").validate(desc)
    plan=load_plan(root,desc,contract);verify_permission(desc,receipt_resolver)
    N=desc["timeline"]["frame_count"];R=desc["timeline"]["sample_rate_hz"]
    # The controller supplies the resolved original; never treat source_ref as
    # a trusted path or claim an unavailable original was checked.
    need(source_path is not None,"resolved original source required")
    source=P(source_path)
    need(source.is_file() and not source.is_symlink() and source.stat().st_size==desc["source"]["bytes"] and file_sha(source)==desc["source"]["content_sha256"],"original source bytes")
    # T01 exact decoded clock is qualified for PCM WAV/FLAC only. The
    # production FFmpeg stream/priming/decode receipt resolver is T02.
    if source_clock is None:
        need("native_clock" not in plan["input_pins"],"native clock resolver required")
        info=sf.info(str(source))
        need(info.format in ("WAV","FLAC") and (info.frames,info.samplerate,info.channels)==(N,R,desc["timeline"]["source_channels"]),"original source clock")
    else:
        from source_clock import NativeClock
        need(isinstance(source_clock,NativeClock) and source_clock.verify(source,desc,plan),"native clock receipt drift")
    pr={v["id"]:v for v in desc["provenance"]};arts={v["id"]:v for v in desc["artifacts"]}
    need(len(pr)==len(desc["provenance"]) and len(arts)==len(desc["artifacts"]) and "source-master" not in arts,"duplicate/reserved id")
    need(all(v["historical_stage"] is None and v["external_receipt_sha256"] is None for v in pr.values()),"T02 evidence resolver required")
    paths={v["path"]:v for v in arts.values()}
    need(len(paths)==len(arts) and "evidence/build-plan.json" in paths,"artifact inventory")
    need(inventory(root)-ENTRIES==set(paths),"unindexed files")
    used=set()
    for k,c in desc["components"].items():
        need(set(c["artifacts"])<=set(arts),"component reference");used.update(c["artifacts"])
        need(c["status"]=="AVAILABLE" or bool(c["reason"]),"component reason")
        need(c["status"] not in ("NOT_RUN","NOT_APPLICABLE") or not c["artifacts"],"inactive output")
    need(used==set(arts),"orphan artifacts")
    data={};feature_keys={}
    rv=validator(contract,"records.schema.json")
    metadata=read_json(safe(root,"metadata.json"))
    need(isinstance(metadata,dict) and metadata.get("content_sha256")==desc["source"]["content_sha256"],"metadata source")
    for k in ("title","artist","language"):
        need(metadata.get(k) is None or isinstance(metadata[k],str),"declared metadata")
    for a in arts.values():
        p=safe(root,a["path"])
        need(p.stat().st_size==a["bytes"] and file_sha(p)==a["sha256"] and a["provenance_id"] in pr,"artifact bytes/provenance")
        ext=p.suffix;mime={".json":"application/json",".jsonl":"application/x-ndjson",".npz":"application/x-npz",".wav":"audio/wav",".flac":"audio/flac"}
        need(mime.get(ext)==a["media_type"],"media type")
        w=a["waveform"]
        if ext in (".wav",".flac"):
            need(w is not None,"missing waveform descriptor");validate_wave(p,w,N,R)
            need(p.stem==w["track"],"waveform path/track role")
            need(w["mapping"]!="ALIGNED_FULL" or w["recipe_sha256"] in plan["methods"].values(),"alignment recipe not pinned")
        else:
            need(w is None,"non-audio waveform descriptor")
        if ext==".json":
            z=read_json(p);need(isinstance(z,dict),"JSON object")
            if a["path"]=="evidence/stage-links.json":
                need(stage_resolver is not None and stage_resolver(z,desc,plan) is True,"native stage evidence resolver required")
            elif a["path"] in ("evidence/song-review.json","evidence/creative-adaptation.json"):
                need(semantic_resolver is not None,"T03U semantic resolver required")
            data[a["id"]]=z
        elif ext==".jsonl":
            rows=[]
            for line in p.read_text(encoding="utf-8").splitlines():
                need(bool(line.strip()),"empty JSONL row")
                z=json.loads(line);canonical(z);rv.validate(z)
                expected_kind={"beats":"beat","notes":"note","chords":"chord","sections":"section","lyrics":"lyric","expression":"expression","activity":"activity","onsets":"onset","key":"key"}.get(p.stem)
                if a["path"].startswith("events/"):
                    need(expected_kind is not None and z["record_type"]=="event" and z["kind"]==expected_kind,"event file kind")
                else:need(a["path"]=="assets/intervals.jsonl" and z["record_type"]=="interval_asset","asset file kind")
                interval(z["start_frame"],z["end_frame"],N)
                need(z["provenance_id"] in pr and z["state"]!="INDEPENDENTLY_VERIFIED","unresolved record evidence")
                rows.append(z)
            need(len({z["id"] for z in rows})==len(rows),"duplicate record id")
            data[a["id"]]=rows
        elif ext==".npz":
            spec=metadata.get("features",{}).get(a["id"])
            need(isinstance(spec,dict) and isinstance(spec.get("arrays"),dict),"feature descriptor")
            with np.load(p,allow_pickle=False) as f:
                need(set(f.files)==set(spec["arrays"]) and bool(f.files),"array keys")
                for k in f.files:
                    x=f[k];d=spec["arrays"][k]
                    need(x.dtype.kind in "biuf" and x.dtype.byteorder!=">" and list(x.shape)==d["shape"] and str(x.dtype)==d["dtype"] and bool(d["unit"]) and len(d["axes"])==x.ndim,"array descriptor")
                    need(np.isfinite(x).all(),"nonfinite array")
                if a["path"]=="features/pitch.npz":
                    need({"frame","hz","valid","rms"}<=set(f.files),"pitch keys")
                    t,h,v,e=(f[k] for k in ("frame","hz","valid","rms"))
                    need(t.dtype==np.int64 and h.dtype==np.float32 and v.dtype==np.bool_ and e.dtype==np.float32 and t.ndim==1 and t.shape==h.shape==v.shape==e.shape and len(t)>0,"pitch shape")
                    need((t>=0).all() and (t<N).all() and (np.diff(t)>0).all() and (e>=0).all() and (h[v]>0).all() and (h[~v]==0).all(),"pitch mask/bounds")
                feature_keys[a["id"]]={k:tuple(f[k].shape) for k in f.files}
    # Native aligned waveform geometry must be authenticated by its own
    # scope resolver; recipe hashes alone cannot qualify native estimates.
    if "evidence/stage-links.json" in paths and any(a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL" for a in arts.values()):
        need(alignment_resolver is not None and alignment_resolver(root,desc,plan) is True,"native alignment qualification required")
    semantic_paths={"evidence/song-review.json","evidence/creative-adaptation.json","evidence/semantic-run.json"}
    if semantic_paths & set(paths):
        need(semantic_paths <= set(paths) and semantic_resolver is not None and semantic_resolver(root,desc,plan,parts) is True,"semantic pair/run binding")
    record_ids=set()
    for aid,z in data.items():
        if not isinstance(z,list):continue
        for row in z:
            need(row["id"] not in record_ids,"duplicate package record id");record_ids.add(row["id"])
            if row["record_type"]!="interval_asset":continue
            ids=row["source_artifact_ids"];op=row["recipe"]["operation"]
            need(row["recipe"]["recipe_sha256"] in plan["methods"].values(),"interval recipe not pinned")
            if "source-master" in ids:
                need(ids==["source-master"] and op=="SLICE" and row["track"]=="mix","invalid source-master interval")
                # Original source bytes and source clock are verified above.
                # Native decoded mix has identical source-frame coordinates.
                map_interval(row["start_frame"],row["end_frame"],N,R,R,N)
                continue
            need(all(i in arts and arts[i]["waveform"] is not None for i in ids),"interval waveform references")
            ws=[arts[i]["waveform"] for i in ids]
            need(all(w["mapping"]=="ALIGNED_FULL" for w in ws),"unknown interval alignment")
            if op=="SLICE":need(len(ws)==1 and ws[0]["track"]==row["track"],"slice track")
            else:need(len(ws)==3 and {w["track"] for w in ws}=={"bass","drums","other"} and row["track"]=="accompaniment","sum tracks")
            need(len({(w["sample_rate_hz"],w["channels"],w["frame_count"]) for w in ws})==1,"sum alignment")
            w=ws[0];map_interval(row["start_frame"],row["end_frame"],N,R,w["sample_rate_hz"],w["frame_count"])
    # A part indexes real data, not just a claimed arbitrary offset.
    need(len({x["id"] for x in parts})==len(parts),"duplicate part")
    for part in parts:
        need(part["artifact_id"] in desc["components"][part["component_key"]]["artifacts"] and part["state"]!="INDEPENDENTLY_VERIFIED","part binding")
        a=arts[part["artifact_id"]];loc=part["locator_json"];kind=loc.get("kind")
        if part["start_frame"] is not None:interval(part["start_frame"],part["end_frame"],N)
        else:need(part["end_frame"] is None,"part end without start")
        if kind=="record":
            z=data.get(a["id"]);need(isinstance(z,list),"record artifact")
            hits=[v for v in z if v["id"]==loc.get("id")]
            need(len(hits)==1 and (part["start_frame"],part["end_frame"])==(hits[0]["start_frame"],hits[0]["end_frame"]),"record locator/time")
            need(part["kind"]==hits[0]["kind"] and part["state"]==hits[0]["state"],"record locator kind/state")
        elif kind=="audio":
            w=a["waveform"];need(w is not None and w["mapping"]=="ALIGNED_FULL","audio locator")
            map_interval(part["start_frame"],part["end_frame"],N,R,w["sample_rate_hz"],w["frame_count"])
        elif kind=="array":
            shape=feature_keys.get(a["id"],{}).get(loc.get("key"));lo,hi=loc.get("start"),loc.get("end")
            need(shape is not None and len(shape)>0 and type(lo) is int and type(hi) is int and 0<=lo<hi<=shape[0],"array locator")
            need(part["start_frame"] is None,"array time mapping not qualified in T01")
        elif kind=="json_pointer":
            z=data.get(a["id"]);pointer=loc.get("pointer")
            need(isinstance(z,dict) and isinstance(pointer,str) and pointer.startswith("/"),"JSON pointer")
            for item in pointer[1:].split("/"):
                need(re.search(r"~(?![01])",item) is None,"invalid pointer escape")
                key=item.replace("~1","/").replace("~0","~")
                if isinstance(z,dict):
                    need(key in z,"JSON pointer key");z=z[key]
                elif isinstance(z,list):
                    need(re.fullmatch(r"0|[1-9][0-9]*",key) is not None and int(key)<len(z),"JSON pointer index");z=z[int(key)]
                else:raise ValueError("JSON pointer scalar")
            need(part["start_frame"] is None,"JSON pointer time mapping not qualified")
        elif kind=="whole":
            need(part["start_frame"] is None,"whole locator with time")
        else:raise ValueError("locator not qualified in T01")
    need(set(summaries)=={"package","components","artifacts"} and set(summaries["components"])==set(COMPONENTS) and set(summaries["artifacts"])==set(arts),"summary coverage")
    for s in [summaries["package"],*summaries["components"].values(),*summaries["artifacts"].values()]:
        need(set(s)=={"summary_md","summary_json"} and isinstance(s["summary_md"],str) and bool(s["summary_md"].strip()) and isinstance(s["summary_json"],dict),"summary shape");canonical(s)
    for k,c in desc["components"].items():
        metrics=summaries["components"][k]["summary_json"]
        if "artifact_count" in metrics:need(metrics["artifact_count"]==len(c["artifacts"]),"summary artifact count")
    # Deterministic profile predicate: required files present + nonempty decoded
    # records/arrays; full stems required for generation profile. Actual domain
    # quality/semantic truth remains T02/T03U/T04, not a file count claim.
    required=plan["profile"]["required"]
    complete=True
    for k,paths_required in required.items():
        c=desc["components"][k];local=[arts[i] for i in c["artifacts"]]
        def meets(path):
            hits=[v for v in local if v["path"]==path or (path.startswith("audio/") and v["path"] in (path+".wav",path+".flac"))]
            if len(hits)!=1:return False
            a=hits[0];z=data.get(a["id"])
            if path.startswith("audio/"):return a["waveform"]["mapping"]=="ALIGNED_FULL"
            if isinstance(z,list):return bool(z)
            if path.endswith(".npz"):return bool(feature_keys.get(a["id"])) and all(all(n>0 for n in s) for s in feature_keys[a["id"]].values())
            return isinstance(z,dict) and bool(z)
        ok=all(meets(path) for path in paths_required)
        need(c["status"]!="AVAILABLE" or ok,"false available required component")
        if not (ok and c["status"]=="AVAILABLE"):complete=False
    # No T01-only build can be complete without verified domain-stage evidence.
    need(desc["build"]["status"]==("COMPLETE" if complete else "PARTIAL"),"false package completion")
    return plan
def table_rows(db):
    db.row_factory=sqlite3.Row
    result={}
    for table,order in TABLES.items():
        rows=[]
        for row in db.execute("SELECT * FROM "+table+" ORDER BY "+order):
            d=dict(row)
            for k,v in list(d.items()):
                if k.endswith("_json"):d[k]=json.loads(v)
            if table=="package":d.pop("build_id")
            rows.append(d)
        result[table]=rows
    return result
def build_identity(db):
    return digest(canonical({"domain":"audio-kg-sap-build/1","index":table_rows(db)}))
def summary(s):return s["summary_md"],jsonbytes(s["summary_json"])
def insert(db,table,row):
    db.execute("INSERT INTO "+table+" ("+",".join(row)+") VALUES ("+",".join("?" for _ in row)+")",tuple(jsonbytes(v) if k.endswith("_json") and not isinstance(v,str) else v for k,v in row.items()))
def index(root,desc,summaries,parts,contract):
    f=root/"manifest.sqlite";need(not f.exists(),"index already exists")
    with sqlite3.connect(f) as db:
        db.executescript((contract/"manifest-index.sql").read_text())
        s,b,t=desc["source"],desc["build"],desc["timeline"];md,j=summary(summaries["package"])
        meta=read_json(root/"metadata.json")
        insert(db,"package",dict(singleton=1,format=desc["format"],content_sha256=s["content_sha256"],source_bytes=s["bytes"],source_ref=s["source_ref"],decode_recipe_sha256=s["decode_recipe_sha256"],build_id="0"*64,plan_sha256=b["plan_sha256"],producer_head=b["producer_head"],producer_manifest_sha256=b["producer_manifest_sha256"],profile_sha256=b["profile_sha256"],status=b["status"],sample_rate_hz=t["sample_rate_hz"],frame_count=t["frame_count"],source_channels=t["source_channels"],title=meta.get("title"),artist=meta.get("artist"),language=meta.get("language"),summary_md=md,summary_json=j,accepted_claims=0))
        for k,v in desc["rights"].items():insert(db,"rights",dict(usage=k,**v))
        for k,v in desc["components"].items():
            md,j=summary(summaries["components"][k]);insert(db,"component",dict(key=k,status=v["status"],reason=v["reason"],summary_md=md,summary_json=j))
        for v in desc["provenance"]:insert(db,"provenance",dict(id=v["id"],method=v["method"],descriptor_json=v))
        for v in desc["artifacts"]:
            md,j=summary(summaries["artifacts"][v["id"]]);insert(db,"artifact",dict(id=v["id"],path=v["path"],sha256=v["sha256"],bytes=v["bytes"],media_type=v["media_type"],provenance_id=v["provenance_id"],summary_md=md,summary_json=j,descriptor_json=v))
        for k,v in desc["components"].items():
            for a in v["artifacts"]:insert(db,"component_artifact",dict(component_key=k,artifact_id=a))
        for p in parts:insert(db,"part",p)
        bid=build_identity(db);db.execute("UPDATE package SET build_id=?",(bid,))
        need(db.execute("PRAGMA integrity_check").fetchone()[0]=="ok" and not db.execute("PRAGMA foreign_key_check").fetchall(),"index integrity")
    db.close();return bid
def escape(x):
    # Plain text summary projection, never render untrusted source text as MD links.
    return re.sub(r"([\\\x60*_{}\[\]()<>#!|])",r"\\\1",str(x).replace("\r"," ").replace("\n"," "))
def render(db):
    db.row_factory=sqlite3.Row;p=db.execute("SELECT * FROM package").fetchone()
    lines=["# Song asset manifest","",f"Format: {p['format']}",f"Build: {p['build_id']}",f"Status: {p['status']}",f"Source clock: {p['frame_count']} frames at {p['sample_rate_hz']} Hz"]
    for k in ("title","artist","language"):
        lines.append(k.title()+": "+escape(p[k] if p[k] is not None else "Unknown"))
    lines+=["",escape(p["summary_md"]),"","## Components"]
    for c in db.execute("SELECT * FROM component ORDER BY key"):
        lines += ["",f"### {c['key']} — {c['status']}",escape(c["summary_md"])]
        if c["reason"]:lines.append("Reason: "+escape(c["reason"]))
        for a in db.execute("SELECT a.* FROM artifact a JOIN component_artifact c ON c.artifact_id=a.id WHERE c.component_key=? ORDER BY a.path",(c["key"],)):
            lines.append("- ["+escape(a["path"])+"]("+quote(a["path"],safe="/")+") — "+escape(a["summary_md"]))
            for x in db.execute("SELECT label,summary_md FROM part WHERE component_key=? AND artifact_id=? ORDER BY id LIMIT 5",(c["key"],a["id"])):
                lines.append("  - "+escape(x["label"])+": "+escape(x["summary_md"]))
    lines += ["","## Usage status"]+[f"- {u}: {s}" for u,s in db.execute("SELECT usage,status FROM rights ORDER BY usage")]
    return ("\n".join(lines)+"\n").encode("utf-8")
def ro(p):
    db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro&immutable=1",uri=True);db.execute("PRAGMA foreign_keys=ON");return db
def seal_value(root,db,*,version=1):
    need(version in (1,2),"seal version")
    p=db.execute("SELECT content_sha256,plan_sha256,build_id FROM package").fetchone()
    a=[list(x) for x in db.execute("SELECT id,path,bytes,sha256 FROM artifact ORDER BY id")]
    return dict(format="audio-kg-sap-seal/"+str(version),content_sha256=p[0],plan_sha256=p[1],build_id=p[2],manifest_sqlite_sha256=file_sha(root/"manifest.sqlite"),manifest_md_sha256=file_sha(root/"manifest.md"),artifact_inventory_sha256=digest(canonical(a)))
def verify(root,expected_seal=None):
    need(not any((root/x).exists() for x in ("manifest.sqlite-wal","manifest.sqlite-shm","manifest.sqlite-journal")),"open journal")
    for x in ENTRIES:safe(root,x)
    if expected_seal is not None:need(file_sha(root/"seal.json")==expected_seal,"seal anchor")
    db=ro(root/"manifest.sqlite")
    try:
        need(db.execute("PRAGMA integrity_check").fetchone()[0]=="ok" and not db.execute("PRAGMA foreign_key_check").fetchall(),"index readback")
        p=db.execute("SELECT build_id,plan_sha256 FROM package").fetchone()
        need(p is not None and build_identity(db)==p[0],"logical result identity")
        need(file_sha(safe(root,"evidence/build-plan.json"))==p[1],"plan identity")
        paths=set()
        for path,n,h in db.execute("SELECT path,bytes,sha256 FROM artifact"):
            f=safe(root,path);need(f.stat().st_size==n and file_sha(f)==h,"artifact readback");paths.add(path)
        need(inventory(root)==paths|ENTRIES,"readback inventory")
        seal=read_json(root/"seal.json")
        descriptor=json.loads(db.execute("SELECT summary_json FROM package").fetchone()[0]).get("sap_v2_output")
        # Historical P05 used v1 seals with a v2 role descriptor and legacy
        # Markdown. The explicit seal wire version selects the renderer.
        need(seal.get("format") in ("audio-kg-sap-seal/1","audio-kg-sap-seal/2"),"unknown seal version")
        version=2 if seal["format"]=="audio-kg-sap-seal/2" else 1
        need(version==1 or descriptor is not None,"v2 seal requires output descriptor")
        if version==2:
            from sap_v2_contract import render_indexed_manifest
            markdown=render_indexed_manifest(root,None)
        else:markdown=render(db)
        need(markdown==(root/"manifest.md").read_bytes(),"markdown mismatch")
        need(seal==seal_value(root,db,version=version),"seal mismatch")
        return p[0]
    finally:db.close()
def publish(root,dest,desc,summaries,parts,contract,receipt_resolver=None,*,source_path=None,stage_resolver=None,source_clock=None,semantic_resolver=None,alignment_resolver=None):
    """Only private fresh staging; no overwrite of published results."""
    root,dest,contract=map(P,(root,dest,contract))
    need(root.is_dir() and not root.is_symlink() and not (inventory(root)&ENTRIES),"fresh staging")
    validate(root,desc,summaries,parts,contract,receipt_resolver,source_path=source_path,stage_resolver=stage_resolver,source_clock=source_clock,semantic_resolver=semantic_resolver,alignment_resolver=alignment_resolver)
    bid=index(root,desc,summaries,parts,contract)
    db=ro(root/"manifest.sqlite")
    try:
        (root/"manifest.md").write_bytes(render(db));put_json(root/"seal.json",seal_value(root,db))
    finally:db.close()
    verify(root)
    final=dest/desc["source"]["content_sha256"]/bid
    final.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if final.exists():
        need(verify(final)==bid,"existing result mismatch");return final
    # Existing controller serializes package publication; no parallel writers
    # for same content. Nonempty published directory cannot be replaced by rename.
    for p in root.rglob("*"):
        if p.is_file():
            with p.open("rb") as f:os.fsync(f.fileno())
    for p in sorted([p for p in root.rglob("*") if p.is_dir()]+[root],key=lambda p:-len(p.parts)):
        fd=os.open(p,os.O_RDONLY);os.fsync(fd);os.close(fd)
    os.rename(root,final)
    fd=os.open(final.parent,os.O_RDONLY);os.fsync(fd);os.close(fd)
    return final
