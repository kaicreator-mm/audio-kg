"""A02 batch-bound local source-clock preflight and reusable native PCM.
No new feature extraction, provider, GPU, or B5 access. Trusted controller
binds the request/source/code to B02 before the only admitted attempt.
"""
import hashlib,json,os,pathlib,subprocess,sys
import numpy as np
import sap
from source_clock import NativeClock
from shared_pipeline.contracts import Reject
import v02_local_intake as intake

P=pathlib.Path
MAX=128*1024**2

def supported(m):
    return m["rate"] in (22050,44100,48000) and m["channels"] in (1,2) and 20<=m["duration_metadata_seconds"]<=360

def bound(t):
    r,n,c=(t[k] for k in ("sample_rate_hz","frame_count","source_channels"))
    return r in (22050,44100,48000) and c in (1,2) and 20*r<=n<=360*r and n*c*4<=MAX

def scope(z,m,a):
    sap.need(z["format"]=="audio-kg-v02-r1-clock-request/2" and z["batch"] in ("E08","E09","E10") and
        type(z["ordinal"]) is int and 1<=z["ordinal"]<=20 and z["final_access"]==0 and
        m["batch"]==a["batch"]==z["batch"] and m["runtime"]=="NOT_ADMITTED" and m["final_access"]==m["acceptedClaims"]==a["acceptedClaims"]==0 and
        a["scope"]=="A02_NATIVE_CLOCK_ONLY" and a["execution_authorized"] is True and a["membership_sha256"]==z["membership_sha256"] and
        a["comment_id"]==z["admission_comment"] and a["source_root"]=="/mnt/e/Music/MM","A02 scope")
    members=m["members"]
    sap.need(len(members)==20 and {v["ordinal"] for v in members}==set(range(1,21)) and len({v["source_sha256"] for v in members})==20,"fixed membership")
    chosen=next(v for v in members if v["ordinal"]==z["ordinal"])
    sap.need(chosen["source_sha256"]==z["row"]["source_sha256"],"A02 member identity")

def request(path,pin):
    raw=path.read_bytes();sap.need(sap.digest(raw)==pin,"A02 request pin")
    z=json.loads(raw)
    def read_pinned(path,h):
        p=P(path);sap.need(p.is_absolute() and p.is_file() and not p.is_symlink(),"A02 receipt path")
        raw=p.read_bytes();sap.need(sap.digest(raw)==h,"A02 receipt pin");return json.loads(raw)
    m=read_pinned(z["membership_path"],z["membership_sha256"])
    a=read_pinned(z["admission_path"],z["admission_sha256"])
    scope(z,m,a)
    row=z["row"];root=P("/mnt/e/Music/MM");source=root/row["path"]
    sap.need(source.resolve().is_relative_to(root.resolve()) and source.is_file() and not source.is_symlink() and
             list(intake.stamp(source))==row["stamp"] and sap.file_sha(source)==row["source_sha256"],"A02 source identity")
    return z,source

def main(action,path,pin,folder):
    z,source=request(path,pin);row=z["row"];m=row["metadata"]
    base=dict(format="audio-kg-v02-r1-clock-result/2",batch=z["batch"],request_sha256=pin,ordinal=z["ordinal"],
              source_sha256=row["source_sha256"],membership_sha256=z["membership_sha256"],final_access=0,acceptedClaims=0)
    out=folder/"clock.json";pcm=folder/"native.f32"
    if action=="verify":
        v=json.loads(out.read_bytes())
        sap.need(all(v[k]==x for k,x in base.items()),"A02 result identity")
        if v["status"]=="DONE":
            t=v["receipt"]["timeline"]
            sap.need(bound(t) and (t["sample_rate_hz"],t["source_channels"])==(m["rate"],m["channels"]) and supported(m),"A02 retained geometry")
            n,c=t["frame_count"],t["source_channels"]
            sap.need(pcm.stat().st_size==n*c*4,"A02 retained bytes")
            a=np.memmap(pcm,dtype="<f4",mode="r",shape=(n,c))
            NativeClock.restore(source,v["receipt"],a,authorize=lambda r:r==v["receipt"] and r["source_sha256"]==row["source_sha256"])
            sap.need(v["decode_attempts"]==1 and v["receipt"]["decoded_pcm_sha256"]==sap.file_sha(pcm),"A02 PCM pin")
        else:
            sap.need(v["status"]=="FAILED" and not pcm.exists() and
                     ((v["reason"]=="UNSUPPORTED_METADATA_GEOMETRY" and not supported(m) and v["decode_attempts"]==0) or
                      (v["reason"] in ("UNSUPPORTED_NATIVE_GEOMETRY","DECODER_FAILED","DECODE_OUTPUT_EXCEEDS_BOUND","DECODER_TIMEOUT","NATIVE_CLOCK_PROBE_ERRORS","NATIVE_DECODED_SCOPE") and v["decode_attempts"]==1)),"A02 typed failure")
        return
    sap.need(action=="run" and not out.exists() and not pcm.exists(),"A02 fresh output")
    if not supported(m):
        v=dict(base,status="FAILED",reason="UNSUPPORTED_METADATA_GEOMETRY",decode_attempts=0)
    else:
        try:
            native=NativeClock(source,row["source_sha256"],duration="long-360",keep_pcm=True)
            t=native.timeline
            sap.need((t["sample_rate_hz"],t["source_channels"])==(m["rate"],m["channels"]),"A02 metadata clock drift")
            if not bound(t):
                v=dict(base,status="FAILED",reason="UNSUPPORTED_NATIVE_GEOMETRY",decode_attempts=1)
            else:
                with pcm.open("xb") as f:
                    f.write(native.pcm.tobytes(order="C"));f.flush();os.fsync(f.fileno())
                v=dict(base,status="DONE",decode_attempts=1,receipt=native.receipt)
        except Reject as ex:
            if ex.code not in ("DECODER_FAILED","DECODE_OUTPUT_EXCEEDS_BOUND","DECODER_TIMEOUT"):raise
            v=dict(base,status="FAILED",reason=ex.code,decode_attempts=1)
        except ValueError as ex:
            reasons={"native clock probe errors":"NATIVE_CLOCK_PROBE_ERRORS","native decoded scope":"NATIVE_DECODED_SCOPE"}
            if str(ex) not in reasons:raise
            v=dict(base,status="FAILED",reason=reasons[str(ex)],decode_attempts=1)
    sap.need(list(intake.stamp(source))==row["stamp"] and sap.file_sha(source)==row["source_sha256"],"A02 source drift after work")
    with out.open("xb") as f:
        f.write(sap.canonical(v));f.flush();os.fsync(f.fileno())
if __name__=="__main__":
    main(sys.argv[1],P(sys.argv[2]),sys.argv[3],P(os.environ["AUDIO_KG_ATTEMPT_DIR"]))

