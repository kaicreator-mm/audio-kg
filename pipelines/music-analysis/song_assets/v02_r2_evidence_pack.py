"""R2 B03: lossless native-frame candidate evidence pack.

Inputs are already retained and source-bound. No audio decode, provider call,
claim promotion, or tool execution. Caller supplies trusted exact catalog and
manifest/receipt pins; this module does not issue permission.
"""
import math
import json
from v02_r2_knowledge_context import canonical,sha,pilot_context,require
from r03q_combined import DIMENSIONS
from v02_r2_capability_catalog import evidence_route

VALUE_FIELDS={
 "activity":("label","rms"),
 "beats":("bar_index","bpm","downbeat","index"),
 "chords":("label","label_state","score","vocabulary"),
 "notes":("f0_hz","midi","pitch_curve_asset_id","velocity"),
}
COMMON=("ref","start_frame","end_frame","state","track","flags")
COLUMNS={k:COMMON+v for k,v in VALUE_FIELDS.items()}
COLUMNS["intervals"]=("ref","start_frame","end_frame","kind","state","flags")
PREFIX={"activity":"A","beats":"B","chords":"H","notes":"N","intervals":"I"}
EVENT_KEYS={"id","start_frame","end_frame","start_s","end_s","state","track","flags","value"}
INTERVAL_KEYS={"id","start_frame","end_frame","start_s","end_s","kind","state","flags"}

def clock_check(clock):
    require(clock.get("kind")=="DECODED_SOURCE_FRAME" and clock.get("interval_semantics")=="HALF_OPEN"
        and type(clock.get("frame_count")) is int and clock["frame_count"]>0
        and type(clock.get("sample_rate_hz")) is int and clock["sample_rate_hz"]>0
        and type(clock.get("source_channels")) is int and clock["source_channels"]>0,"native clock")
def span(clock,k,s,e):
    require(type(s) is int and 0<=s<clock["frame_count"],"start frame")
    require((k=="beats" and e is None) or (k!="beats" and type(e) is int and s<e<=clock["frame_count"]),"end frame")
def seconds(clock,f):return None if f is None else round(f/clock["sample_rate_hz"],3)

def encode(t):
    require(set(t)=={"clock","event_streams","interval_candidates","notes","pilot_id"},"timeline shape")
    clock=t["clock"];clock_check(clock)
    require(set(t["event_streams"])==set(VALUE_FIELDS),"stream inventory")
    require(isinstance(t["notes"],str) and isinstance(t["pilot_id"],str) and t["pilot_id"],"timeline metadata")
    out={"format":"audio-kg-r2-compact-timeline/1","clock":clock,"pilot_id":t["pilot_id"],"notes":t["notes"],
         "columns":{k:list(v) for k,v in COLUMNS.items()},"dictionaries":{},"events":{},"intervals":[]}
    aliases={};ids=set()
    for k in COLUMNS:
        rows=t["interval_candidates"] if k=="intervals" else t["event_streams"][k]
        require(isinstance(rows,list),"stream rows")
        dictionaries={str(i):[] for i in (3,4,5)}
        lookup={i:{} for i in dictionaries}
        packed=[]
        for n,r in enumerate(rows,1):
            require(set(r)==(INTERVAL_KEYS if k=="intervals" else EVENT_KEYS),"row shape")
            oid=r["id"];ref=PREFIX[k]+str(n)
            require(isinstance(oid,str) and oid and oid not in ids,"duplicate timeline id")
            ids.add(oid);aliases[ref]=oid
            s,e=r["start_frame"],r["end_frame"];span(clock,k,s,e)
            require(r["start_s"]==seconds(clock,s) and r["end_s"]==seconds(clock,e),"seconds/native frame drift")
            require(isinstance(r["state"],str) and isinstance(r["flags"],list),"state/flags")
            if k=="intervals":
                row=[ref,s,e,r["kind"],r["state"],r["flags"]]
            else:
                require(set(r["value"])==set(VALUE_FIELDS[k]),"event value shape")
                row=[ref,s,e,r["state"],r["track"],r["flags"]]+[r["value"][x] for x in VALUE_FIELDS[k]]
            require(isinstance(row[3],str) and isinstance(row[4],str),"categorical value")
            for i in dictionaries:
                j=int(i);v=row[j];key=canonical(v)
                if key not in lookup[i]:
                    lookup[i][key]=len(dictionaries[i]);dictionaries[i].append(v)
                row[j]=lookup[i][key]
            packed.append(row)
        out["dictionaries"][k]=dictionaries
        if k=="intervals":out["intervals"]=packed
        else:out["events"][k]=packed
    require(not ids.intersection(aliases),"alias collision")
    alias={"format":"audio-kg-r2-timeline-alias-map/1","aliases":aliases,"compact_sha256":sha(canonical(out)),
           "original_canonical_sha256":sha(canonical(t))}
    require(decode(out,alias)==t and canonical(decode(out,alias))==canonical(t),"timeline roundtrip")
    return out,alias

def decode(c,a):
    require(c.get("format")=="audio-kg-r2-compact-timeline/1" and a.get("format")=="audio-kg-r2-timeline-alias-map/1"
        and a.get("compact_sha256")==sha(canonical(c)),"compact binding")
    require(c["columns"]=={k:list(v) for k,v in COLUMNS.items()} and set(c["events"])==set(VALUE_FIELDS)
        and set(c["dictionaries"])==set(COLUMNS),"compact schema")
    clock=c["clock"];clock_check(clock);aliases=a["aliases"]
    require(isinstance(aliases,dict) and all(isinstance(v,str) and v for v in aliases.values())
            and len(set(aliases.values()))==len(aliases),"alias map")
    seen=set();t={"clock":clock,"pilot_id":c["pilot_id"],"notes":c["notes"],"event_streams":{},"interval_candidates":[]}
    for k,cols in COLUMNS.items():
        rows=c["intervals"] if k=="intervals" else c["events"][k]
        d=c["dictionaries"][k];require(set(d)=={"3","4","5"} and all(isinstance(x,list) for x in d.values()),"dictionary schema")
        target=[]
        for n,packed in enumerate(rows,1):
            require(isinstance(packed,list) and len(packed)==len(cols),"compact row width")
            row=list(packed);ref,s,e=row[:3]
            require(ref==PREFIX[k]+str(n) and ref in aliases and ref not in seen,"alias reference")
            seen.add(ref);span(clock,k,s,e)
            for i,values in d.items():
                j=int(i);v=row[j];require(type(v) is int and 0<=v<len(values),"dictionary index");row[j]=values[v]
            require(isinstance(row[3],str) and isinstance(row[4],str) and isinstance(row[5],list),"decoded categories")
            r={"id":aliases[ref],"start_frame":s,"end_frame":e,"start_s":seconds(clock,s),"end_s":seconds(clock,e)}
            if k=="intervals":r.update(kind=row[3],state=row[4],flags=row[5])
            else:r.update(state=row[3],track=row[4],flags=row[5],value=dict(zip(VALUE_FIELDS[k],row[6:])))
            target.append(r)
        if k=="intervals":t["interval_candidates"]=target
        else:t["event_streams"][k]=target
    require(seen==set(aliases) and a.get("original_canonical_sha256")==sha(canonical(t)),"roundtrip digest")
    return t

def remap(x,mapping):
    # Only exact IDs, never substring replacements or invented references.
    if isinstance(x,str):return mapping.get(x,x)
    if isinstance(x,list):return [remap(v,mapping) for v in x]
    if isinstance(x,dict):
        y={mapping.get(k,k):remap(v,mapping) for k,v in x.items()}
        require(len(y)==len(x),"reference key collision");return y
    return x

def acoustic_geometry(a,clock):
    require(a["clock"]==clock,"acoustic clock")
    rate=clock["sample_rate_hz"];frames=clock["frame_count"]
    rows=a["one_second_windows"]
    require(len(rows)==(frames+rate-1)//rate,"acoustic window count")
    for i,r in enumerate(rows):
        require(type(r["start_frame"]) is int and type(r["end_frame"]) is int
                and r["start_frame"]==i*rate and r["end_frame"]==min((i+1)*rate,frames),"acoustic window geometry")
        require(all(type(r.get(k)) in (float,int) and math.isfinite(r[k]) for k in ("rms_dbfs","sample_peak_dbfs")),"acoustic finite")
    tail=frames%rate
    require(a["last_partial_window"]==(rows[-1] if tail else None),"acoustic tail window")
    return {"windows":len(rows),"tail_frames":tail}

def build_pack(*,evidence_raw,timeline_raw,manifest_raw,manifest_sha256,acoustics_raw,receipt_raw,receipt_sha256,catalog):
    require(sha(manifest_raw)==manifest_sha256,"manifest pin")
    m=json.loads(manifest_raw);e=json.loads(evidence_raw);t=json.loads(timeline_raw);a=json.loads(acoustics_raw)
    for name,raw in (("01_EVIDENCE.json",evidence_raw),("02_TIMELINE.json",timeline_raw)):
        matches=[x for x in m["files"] if x["name"]==name]
        require(len(matches)==1 and matches[0]["bytes"]==len(raw) and matches[0]["sha256"]==sha(raw),"input file pin")
    i=e["identity"];require(i==m["pilot"] and t["pilot_id"]==i["pilot_id"] and t["clock"]==i["native_clock"],"evidence identity")
    context=pilot_context(evidence_raw,manifest_raw,expected_manifest_sha256=manifest_sha256,
        acoustics_raw=acoustics_raw,acoustics_receipt_raw=receipt_raw,expected_acoustics_receipt_sha256=receipt_sha256)
    geometry=acoustic_geometry(a,t["clock"])
    compact,alias=encode(t);mapping={v:k for k,v in alias["aliases"].items()}
    mapped=remap(e,mapping);require(remap(mapped,alias["aliases"])==e,"evidence reference roundtrip")
    require(catalog.get("format")=="audio-kg-v02-r2-capability-projection/1" and catalog.get("acceptedClaims")==0
            and catalog.get("dispatch_authorized") is False,"catalog scope")
    routes={}
    for dim in DIMENSIONS:
        r=evidence_route(catalog,dim)
        routes[dim]={"state":r["status"],"qualification":"CANDIDATE_ROUTE_NOT_EXECUTED",
            "capability_ids":[x["id"] for x in r["capabilities"]],
            "context_state":context["dimensions"][dim]["state"]}
    # Existing algorithm/source provenance remains in evidence, not inferred from B01 routes.
    bundle={"01_EVIDENCE.json":canonical(mapped),"02_TIMELINE_COMPACT.json":canonical(compact),
            "06_MEASURED_ACOUSTICS.json":acoustics_raw,"07_KNOWLEDGE_CONTEXT.json":canonical(context),
            "08_CAPABILITY_ROUTES.json":canonical(routes)}
    index={"format":"audio-kg-r2-evidence-pack/1","source_sha256":i["source_sha256"],"pilot_id":i["pilot_id"],
           "clock":t["clock"],"original_manifest_sha256":manifest_sha256,"original_timeline_sha256":sha(timeline_raw),
           "original_evidence_sha256":sha(evidence_raw),"acoustics_receipt_sha256":receipt_sha256,
           "private_alias_sha256":sha(canonical(alias)),"catalog_sha256":sha(canonical(catalog)),
           "files":[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(bundle.items())],
           "event_counts":{k:len(v) for k,v in t["event_streams"].items()},
           "interval_candidates":len(t["interval_candidates"]),"acoustic_geometry":geometry,
           "permission_scope":m["permission_scope"],"independent_accuracy":"NOT_ASSESSED",
           "acceptedClaims":0,"canonical_import":False,"dispatch_authorized":False}
    return {"files":bundle,"private_alias":alias,"index":index}

SAP_FILES=("events/beats.jsonl","events/chords.jsonl","assets/intervals.jsonl",
           "quality.json","evidence/build-plan.json")
def retained_sap_timeline(*,files,terminal_raw,terminal_sha256,expected_source_sha256):
    """Cross-song adapter for already retained base SAP artifacts only.

    Terminal pin comes from the old exact actual result, not from this adapter.
    Preserve all native records through the compact representation plus explicit
    retained metadata, and expose NOT_RUN rather than fabricating absent stems.
    """
    require(sha(terminal_raw)==terminal_sha256,"SAP terminal pin")
    term=json.loads(terminal_raw)
    require(term["state"]=="DONE" and term["worker_exit"]==term["validator_exit"]==0,"SAP terminal state")
    require(set(files)==set(SAP_FILES),"SAP input inventory")
    for name,raw in files.items():
        row=term["artifacts"]["delivery/k01/"+name]
        require(row["bytes"]==len(raw) and row["sha256"]==sha(raw),"SAP artifact pin")
    plan=json.loads(files["evidence/build-plan.json"]);quality=json.loads(files["quality.json"])
    clock=plan["timeline"];clock_check(clock)
    require(plan["source"]["content_sha256"]==quality["source_sha256"]==expected_source_sha256
        and all(quality["clock"].get(k)==clock[k] for k in ("frame_count","sample_rate_hz","source_channels"))
        and quality["acceptedClaims"]==0,"SAP source clock")
    t={"clock":clock,"pilot_id":"retained-"+expected_source_sha256,"notes":"Retained base SAP technical candidates; no professional truth or provider authority.",
       "event_streams":{k:[] for k in VALUE_FIELDS},"interval_candidates":[]}
    metadata={};originals={}
    for kind,name in (("beats","events/beats.jsonl"),("chords","events/chords.jsonl"),("intervals","assets/intervals.jsonl")):
        rows=[json.loads(line) for line in files[name].splitlines()]
        originals[kind]=rows
        for r in rows:
            s,e=r["start_frame"],r["end_frame"];span(clock,kind,s,e)
            oid=r["id"];require(oid not in metadata,"duplicate SAP id")
            projected={"id":oid,"start_frame":s,"end_frame":e,"start_s":seconds(clock,s),"end_s":seconds(clock,e),"state":r["state"]}
            if kind=="intervals":
                projected.update(kind=r["kind"],flags=[])
                t["interval_candidates"].append(projected)
                used={"id","start_frame","end_frame","state","kind"}
            else:
                projected.update(track=r["track"],flags=r["quality_flags"],value=r["value"])
                t["event_streams"][kind].append(projected)
                used={"id","start_frame","end_frame","state","track","quality_flags","value"}
            metadata[oid]={k:v for k,v in r.items() if k not in used}
    c,a=encode(t)
    decoded=decode(c,a)
    for kind,rows in originals.items():
        out=decoded["interval_candidates"] if kind=="intervals" else decoded["event_streams"][kind]
        rebuilt=[]
        for r in out:
            x={k:v for k,v in r.items() if k not in ("start_s","end_s","flags")}
            if kind!="intervals":x["quality_flags"]=r["flags"]
            rebuilt.append(x|metadata[r["id"]])
        require(canonical(rebuilt)==canonical(rows),"SAP native record roundtrip")
    aliases={v:k for k,v in a["aliases"].items()}
    meta=remap(metadata,aliases)
    require(remap(meta,a["aliases"])==metadata,"SAP metadata roundtrip")
    roles={k:v["status"] for k,v in quality["roles"].items()}
    return {"format":"audio-kg-r2-retained-sap-projection/1","source_sha256":expected_source_sha256,
            "terminal_sha256":terminal_sha256,"input_pins":{k:sha(v) for k,v in sorted(files.items())},
            "compact":c,"private_alias":a,"native_record_metadata":meta,
            "quality":quality,"roles":roles,"acceptedClaims":0,"dispatch_authorized":False,
            "scope":"RETAINED_LOCAL_CANDIDATES_ONLY_NOT_PROVIDER_PACK"}

def materialize(pack,folder,*,verify=False):
    """Trusted local A03 attempt output, with separate private alias map.
    Never upload this directory or grant permission from its contents.
    """
    from pathlib import Path
    import os
    import v02_durable_job as d
    folder=Path(folder);d.private(folder)
    files=pack["files"]
    require(set(files)=={"01_EVIDENCE.json","02_TIMELINE_COMPACT.json","06_MEASURED_ACOUSTICS.json","07_KNOWLEDGE_CONTEXT.json","08_CAPABILITY_ROUTES.json"},"pack inventory")
    index=pack["index"]
    require(index["dispatch_authorized"] is False and index["acceptedClaims"]==0 and index["canonical_import"] is False,"pack scope")
    require(index["files"]==[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(files.items())]
            and index["private_alias_sha256"]==sha(canonical(pack["private_alias"])),"pack digest")
    outputs={"candidate/"+k:v for k,v in files.items()}
    outputs["candidate/09_EVIDENCE_PACK_INDEX.json"]=canonical(index)
    outputs["private/alias-map.json"]=canonical(pack["private_alias"])
    if verify:
        require(all(not p.is_symlink() for p in folder.rglob("*")),"pack symlink")
        actual={str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file()}
        require(actual==set(outputs) and all((folder/k).read_bytes()==v for k,v in outputs.items()),"pack output drift")
        return
    require(not any(folder.iterdir()),"fresh attempt outputs required")
    for sub in ("candidate","private"):
        (folder/sub).mkdir(mode=0o700);d.syncdir(folder)
    for k,v in outputs.items():
        p=folder/k
        with p.open("xb") as f:
            f.write(v);f.flush();os.fsync(f.fileno())
        d.syncdir(p.parent)

def main():
    import argparse,os
    from pathlib import Path
    from v02_r2_capability_catalog import build
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("build","verify"))
    p.add_argument("pilot",type=Path)
    p.add_argument("code_root",type=Path)
    p.add_argument("manifest_sha256")
    p.add_argument("receipt_sha256")
    x=p.parse_args()
    q=x.pilot/"result-review-01/local-evaluation-v1"
    catalog=build(x.code_root,json.loads((x.code_root/"exact-blobs.json").read_bytes()))
    pack=build_pack(evidence_raw=(x.pilot/"01_EVIDENCE.json").read_bytes(),
        timeline_raw=(x.pilot/"02_TIMELINE.json").read_bytes(),
        manifest_raw=(x.pilot/"05_INPUT_MANIFEST.json").read_bytes(),
        manifest_sha256=x.manifest_sha256,acoustics_raw=(q/"06_MEASURED_ACOUSTICS.json").read_bytes(),
        receipt_raw=(q/"evaluation-receipt.json").read_bytes(),receipt_sha256=x.receipt_sha256,catalog=catalog)
    materialize(pack,Path(os.environ["AUDIO_KG_ATTEMPT_DIR"]),verify=x.action=="verify")
if __name__=="__main__":main()
