"""E01 retained-source local canary pack; no provider or rights grant."""
import json,math,re,subprocess,hashlib
from pathlib import Path
import numpy as np
import sap
from v02_r2_knowledge_context import canonical,sha,require,select
from v02_r2_evidence_pack import encode,decode,remap,seconds,span,VALUE_FIELDS,acoustic_geometry
from v02_r2_capability_catalog import evidence_route
from v02_r2_evolution_controller import challenger
from v02_r2_drive_exchange import bind_request
from r03q_combined import DIMENSIONS

def file_sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def project(root,*,expected_seal,source_sha,clock,ordinal):
    root=Path(root);bid=sap.verify(root,expected_seal=expected_seal)
    b=json.loads((root/"evidence/build-plan.json").read_bytes())
    q=json.loads((root/"quality.json").read_bytes())
    require(b["source"]["content_sha256"]==q["source_sha256"]==source_sha and b["timeline"]==clock and q["acceptedClaims"]==0,"sealed source clock")
    t={"clock":clock,"pilot_id":f"E08-{ordinal:02d}","notes":"Retained native technical candidates; activity is an estimate; no confirmed musical truth.","event_streams":{},"interval_candidates":[]}
    meta={};pins={};original={}
    for k in (*VALUE_FIELDS,"intervals"):
        path="assets/intervals.jsonl" if k=="intervals" else "events/"+k+".jsonl"
        raw=(root/path).read_bytes();pins[path]=sha(raw);rows=[json.loads(line) for line in raw.splitlines()]
        original[k]=rows;out=[]
        for r in rows:
            s,e=r["start_frame"],r["end_frame"];span(clock,k,s,e);oid=r["id"]
            require(oid not in meta,"duplicate native record")
            v={k:r[k] for k in ("id","start_frame","end_frame","state")};v.update(start_s=seconds(clock,s),end_s=seconds(clock,e))
            if k=="intervals":
                v.update(kind=r["kind"],flags=[]);used={"id","start_frame","end_frame","state","kind"}
            else:
                v.update(track=r["track"],flags=r["quality_flags"],value=r["value"]);used={"id","start_frame","end_frame","state","track","quality_flags","value"}
            meta[oid]={k:v for k,v in r.items() if k not in used};out.append(v)
        if k=="intervals":t["interval_candidates"]=out
        else:t["event_streams"][k]=out
    c,a=encode(t);recovered=decode(c,a)
    for k,rows in original.items():
        rr=recovered["interval_candidates"] if k=="intervals" else recovered["event_streams"][k]
        reconstructed=[]
        for v in rr:
            z={k:x for k,x in v.items() if k not in ("start_s","end_s","flags")}
            if k!="intervals":z["quality_flags"]=v["flags"]
            reconstructed.append(z|meta[v["id"]])
        require(canonical(reconstructed)==canonical(rows),"native row roundtrip")
    roles={k:v["status"] for k,v in q["roles"].items()}
    mapping={v:k for k,v in a["aliases"].items()}
    return t,c,a,{"build_id":bid,"seal_sha256":expected_seal,"input_pins":pins,"metadata":remap(meta,mapping),"roles":roles,
        "quality_sha256":file_sha(root/"quality.json")}

def acoustics(pcm_path,*,clock,source_sha,expected_pcm_sha,ffmpeg):
    require(file_sha(pcm_path)==expected_pcm_sha,"PCM pin")
    n=clock["frame_count"];rate=clock["sample_rate_hz"];ch=clock["source_channels"]
    require(Path(pcm_path).stat().st_size==n*ch*4 and ch in (1,2),"PCM geometry")
    x=np.memmap(pcm_path,dtype="<f4",mode="r",shape=(n,ch));windows=[];sq=0.;peak=0.;full=0;sumch=np.zeros(ch);sumsq=np.zeros(ch);cross=0.
    def db(v):return round(20*math.log10(max(v,1e-12)),6)
    for lo in range(0,n,rate):
        hi=min(lo+rate,n);v=x[lo:hi].astype(np.float64);require(np.isfinite(v).all(),"finite PCM")
        e=float(np.square(v).sum());p=float(np.abs(v).max());sq+=e;peak=max(peak,p);full+=int((np.abs(v)>=1).sum())
        sumch+=v.sum(axis=0);sumsq+=np.square(v).sum(axis=0)
        if ch==2:cross+=float((v[:,0]*v[:,1]).sum())
        windows.append(dict(start_frame=lo,end_frame=hi,rms_dbfs=db(math.sqrt(e/v.size)),sample_peak_dbfs=db(p)))
    rms=math.sqrt(sq/(n*ch));corr=None
    if ch==2:
        var=sumsq-sumch*sumch/n
        if min(var)>0:corr=float(np.clip((cross-sumch[0]*sumch[1]/n)/math.sqrt(float(var.prod())),-1,1))
    quiet=n
    for lo in range((n-1)//max(1,rate//10)*max(1,rate//10),-1,-max(1,rate//10)):
        v=x[lo:min(lo+max(1,rate//10),n)].astype(np.float64)
        if float(np.mean(v*v))>=1e-6:break
        quiet=lo
    cmd=[str(ffmpeg),"-hide_banner","-nostats","-nostdin","-threads","1","-f","f32le","-ar",str(rate),"-ac",str(ch),"-i",str(pcm_path),"-af","ebur128=peak=true","-f","null","-"]
    z=subprocess.run(cmd,capture_output=True,check=True,timeout=90).stderr.decode(errors="replace").rsplit("Summary:",1)[-1]
    loud={}
    for k,p in (("integrated_lufs",r"I:\s+(-?[\d.]+) LUFS"),("lra_lu",r"LRA:\s+(-?[\d.]+) LU"),("true_peak_dbtp",r"Peak:\s+(-?[\d.]+) dBFS")):
        match=re.search(p,z);require(match is not None,"ebur128 summary");loud[k]=float(match.group(1))
    a={"format":"audio-kg-r2-retained-pcm-measurement/1","source_sha256":source_sha,"pcm_sha256":expected_pcm_sha,"clock":clock,
       **loud,"sample_peak_dbfs":db(peak),"rms_dbfs":db(rms),"crest_db":db(peak)-db(rms),"channel_correlation":corr,
       "samples_at_or_above_full_scale":full,"trailing_quiet":{"start_frame":quiet,"end_frame":n,"threshold_dbfs":-60},
       "one_second_windows":windows,"last_partial_window":windows[-1] if n%rate else None,
       "recipe":{"method":"retained native f32le, no gain; RMS/peak direct; ffmpeg ebur128 true peak","ffmpeg_sha256":file_sha(ffmpeg),"numpy_version":np.__version__},"acceptedClaims":0}
    acoustic_geometry(a,clock)
    return a

def compile_retained(*,root,seal,source_sha,clock,ordinal,pcm_path,pcm_sha,ffmpeg,catalog,membership_sha,clock_receipt_sha):
    t,c,a,priv=project(root,expected_seal=seal,source_sha=source_sha,clock=clock,ordinal=ordinal)
    ac=acoustics(pcm_path,clock=clock,source_sha=source_sha,expected_pcm_sha=pcm_sha,ffmpeg=ffmpeg)
    raw=canonical(ac)
    receipt={"format":"audio-kg-r2-e08-local-measurement-receipt/1","source_sha256":source_sha,"clock_receipt_sha256":clock_receipt_sha,"pcm_sha256":pcm_sha,"measurement_sha256":sha(raw),"seal_sha256":seal,"acceptedClaims":0}
    rp=sha(canonical(receipt));counts={k:len(v) for k,v in t["event_streams"].items()}
    summary={"E_CLOCK":{"state":"MEASURED","clock":clock},"E_BEATS":{"state":"CANDIDATE","count":counts["beats"]},
       "E_CHORDS":{"state":"CANDIDATE_OR_ABSTAIN","count":counts["chords"]},
       "E_NOTES":{"state":"CANDIDATE","count":counts["notes"]},"E_ACTIVITY":{"state":"TECHNICAL_ESTIMATES_ONLY","count":counts["activity"]},
       "E_REL":{"state":"CANDIDATE","intervals":len(t["interval_candidates"]),"warning":"Mechanical/geometry intervals not musical truth"},
       "E_STEM":{"state":"TECHNICAL_ESTIMATES_ONLY","warning":"retained activity and notes only, no independently verified stems"},
       "E_MISSING":{"roles":priv["roles"],"warning":"No professional truth or rights granted"}}
    e={"format":"audio-kg-r2-retained-evidence/1","identity":{"source_sha256":source_sha,"native_clock":clock,"pilot_id":t["pilot_id"]},"summary":summary,"windows":[],"retained_seal_sha256":seal}
    er=canonical(e);context=select(source_sha256=source_sha,evidence_sha256=sha(er),evidence_states={"clock":"MEASURED","acoustics":"MEASURED","beats":"CANDIDATE","chords":"CANDIDATE_OR_ABSTAIN","notes":"CANDIDATE","relations":"CANDIDATE"},supplement_pins={"acoustics_sha256":sha(raw),"acoustics_receipt_sha256":rp})
    routes={}
    for k in DIMENSIONS:
        r=evidence_route(catalog,k);routes[k]={"state":r["status"],"qualification":"CANDIDATE_ROUTE_NOT_EXECUTED","capability_ids":[v["id"] for v in r["capabilities"]],"context_state":context["dimensions"][k]["state"]}
    files={"01_EVIDENCE.json":er,"02_TIMELINE_COMPACT.json":canonical(c),"06_MEASURED_ACOUSTICS.json":raw,"07_KNOWLEDGE_CONTEXT.json":canonical(context),"08_CAPABILITY_ROUTES.json":canonical(routes)}
    idx={"format":"audio-kg-r2-evidence-pack/1","source_sha256":source_sha,"pilot_id":t["pilot_id"],"clock":clock,"membership_sha256":membership_sha,"retained_seal_sha256":seal,"original_evidence_sha256":sha(er),"original_timeline_sha256":sha(canonical(t)),
         "acoustics_receipt_sha256":rp,"private_alias_sha256":sha(canonical(a)),"catalog_sha256":sha(canonical(catalog)),"event_counts":counts,"interval_candidates":len(t["interval_candidates"]),"acoustic_geometry":acoustic_geometry(ac,clock),"files":[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(files.items())],
         "permission_scope":"LOCAL_CANDIDATE_ONLY_NOT_PROVIDER_AUTHORIZED","independent_accuracy":"NOT_ASSESSED","acceptedClaims":0,"canonical_import":False,"dispatch_authorized":False}
    pack={"files":files,"index":idx,"private_alias":a};pin=sha(canonical(idx))
    b,cand,refs=challenger(pack,catalog,expected_index_sha256=pin,task_id=f"AUDIO_KG_V02_R2_E08_{ordinal:02d}_CANARY")
    req,public=bind_request(pack,cand,expected_compiled_sha256=sha(canonical(cand["request"])),expected_index_sha256=pin)
    return public,{"candidate":req,"compiled":cand["request"],"private_alias":a,"retained":priv,"acoustics_receipt":receipt}, {"ordinal":ordinal,"records":sum(counts.values())+len(t["interval_candidates"]),"windows":len(ac["one_second_windows"]),"refs_added":len(refs),"bytes":sum(map(len,public.values())),"candidate_sha256":sha(canonical(req)),"source_sha256":source_sha,"rate":clock["sample_rate_hz"],"dispatch_authorized":False}
