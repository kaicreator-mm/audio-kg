"""P09A scoped registered acoustic capability adapter, not production dispatch.

Uses P04's existing registry/binder and exact upstream algorithm bytes.
The owning caller authenticates registry, recipe, source and attempt.
Only the fixed trusted CPU worker is callable; no arbitrary command input.
"""
import hashlib,json,math,os,pathlib,sys,wave
from importlib import metadata
P=pathlib.Path
CAP="CAP-P04-ACOUSTIC-FRAMES@1"
IMPL="IMPL-P04-ACOUSTIC-FRAMES@1"
ASSET="pipelines/music-analysis/music_algorithms/acoustic_frames.py"
DEPENDENCY="pipelines/music-analysis/music_algorithms/waveform.py"
WORKER="pipelines/music-analysis/song_assets/pipeline_v2_registered_acoustic.py"
ALGORITHM_BLOB="58322a60a9a1f064857aaa533304deb3326233bf"
DEPENDENCY_BLOB="0ed2d3de7bf71037b5381289f1ed1c04c693475d"
ROOT=P(__file__).resolve().parents[3]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def file_sha(p):
    with P(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def need(v,msg):
    if not v:raise ValueError(msg)
def clock(path):
    with wave.open(str(path),"rb") as w:
        need(w.getsampwidth()==2 and w.getcomptype()=="NONE" and w.getnchannels() in (1,2) and 8000<=w.getframerate()<=96000,"PCM16 WAV clock")
        return dict(sample_rate_hz=w.getframerate(),frame_count=w.getnframes(),source_channels=w.getnchannels())
def runtime():
    d=metadata.distribution("numpy")
    record=next(p for p in d.files if str(p).endswith(".dist-info/RECORD"))
    return dict(python_sha256=file_sha(P(sys.executable).resolve()),python_version=sys.version.split()[0],
                numpy_version=d.version,numpy_record_sha256=file_sha(d.locate_file(record)))
def pins():
    a=(ROOT/ASSET).read_bytes();d=(ROOT/DEPENDENCY).read_bytes()
    need(blob(a)==ALGORITHM_BLOB and blob(d)==DEPENDENCY_BLOB,"acoustic dependency drift")
    return {ASSET:sha(a),DEPENDENCY:sha(d),WORKER:file_sha(ROOT/WORKER)}
def scope_for(path,source_sha,start,end):
    need(file_sha(path)==source_sha,"source drift")
    t=clock(path);r=t["sample_rate_hz"]
    need(type(start) is int and type(end) is int and 0<=start<end<=t["frame_count"] and end-start<=8*r,"bounded acoustic interval")
    return dict(track="mix",clock=t,start_frame=start,end_frame=end)
def recipe(path,source_sha,start,end,registry,registry_sha,*,read_blob,authorize_binding,authorize_recipe):
    import sap_v2_contract as c
    import scoped_module_binding as binder
    raw=binder.bind([(registry,registry_sha)],[(CAP,IMPL)],read_asset=lambda p:(ROOT/p).read_bytes(),
                    read_evidence=read_blob,authorize=authorize_binding)
    b=json.loads(raw);m=b["modules"][0]
    need(m["entry"]=="measure" and len(m["assets"])==1 and m["assets"][0]["path"]==ASSET and
         m["assets"][0]["blob"]==ALGORITHM_BLOB,"registered acoustic entry")
    rec=c.canonical(dict(format="audio-kg-registered-acoustic-recipe/1",scope="ADAPTATION_EVALUATION_ONLY",
        capability=CAP,implementation=IMPL,entry="measure",source_sha256=source_sha,
        interval=scope_for(path,source_sha,start,end),registry_sha256=registry_sha,binding_sha256=sha(raw),
        evaluation_sha256=[e["receipt_sha256"] for e in m["evaluations"]],source_pins=pins(),
        runtime=runtime(),pcm_conversion="PCM16_LE_DIV_32768",worker="LOCAL_PROCESS_JSON",acceptedClaims=0))
    need(callable(authorize_recipe) and authorize_recipe(rec) is True,"registered recipe authority")
    return rec,raw
def valid(z,rec):
    if not isinstance(z,dict) or set(z)!={"source_sha256","recipe_sha256","rows","acceptedClaims"}:return False
    if z["source_sha256"]!=rec["source_sha256"] or z["recipe_sha256"]!=sha(canonical(rec)) or z["acceptedClaims"]!=0:return False
    s=rec["interval"];lo=s["start_frame"];hi=s["end_frame"];r=s["clock"]["sample_rate_hz"]
    expected=[(a,min(a+r,hi)) for a in range(lo,hi,r)]
    if not isinstance(z["rows"],list) or len(z["rows"])!=len(expected):return False
    for row,(a,b) in zip(z["rows"],expected):
        if not isinstance(row,dict) or set(row)!={"start_frame","end_frame","rms","peak","above_full_scale"}:return False
        if (row["start_frame"],row["end_frame"])!=(a,b) or type(row["above_full_scale"]) is not int or row["above_full_scale"]!=0:return False
        if not all(type(row[k]) in (int,float) and math.isfinite(row[k]) and 0<=row[k]<=1 for k in ("rms","peak")) or row["rms"]>row["peak"]:return False
    return True
def canonical(z):
    import sap_v2_contract as c
    return c.canonical(z)
def worker(path,raw):
    rec=json.loads(raw);need(canonical(rec)==raw and rec["scope"]=="ADAPTATION_EVALUATION_ONLY" and rec["acceptedClaims"]==0 and
                            rec["capability"]==CAP and rec["implementation"]==IMPL and rec["entry"]=="measure","worker recipe")
    s=rec["interval"];need(scope_for(path,rec["source_sha256"],s["start_frame"],s["end_frame"])==s and pins()==rec["source_pins"] and runtime()==rec["runtime"],"worker recipe drift")
    import numpy as np
    from music_algorithms.acoustic_frames import measure
    a,b=s["start_frame"],s["end_frame"]
    with wave.open(str(path),"rb") as w:
        w.setpos(a);x=np.frombuffer(w.readframes(b-a),dtype="<i2").astype("<f4").reshape(-1,s["clock"]["source_channels"])/32768
    need(len(x)==b-a,"short PCM")
    v=measure(x,s["clock"]["sample_rate_hz"])
    rows=[dict(start_frame=int(l)+a,end_frame=int(h)+a,rms=float(r),peak=float(p),above_full_scale=int(n))
          for l,h,r,p,n in zip(v["start_frame"],v["end_frame"],v["rms_linear"],v["peak_linear"],v["samples_above_full_scale"])]
    z=dict(source_sha256=rec["source_sha256"],recipe_sha256=sha(raw),rows=rows,acceptedClaims=0)
    need(valid(z,rec),"worker output")
    print(json.dumps(z,allow_nan=False,separators=(",",":")),flush=True)
def invoke(db,arm,anchor,child,child_sha,path,rec_raw,binding,expected_head,*,read_blob,admit_arm,admit_child,
           admit_attempt,verify_recipe,verify_inputs,publish_evidence,verify_terminal,env,observe):
    import pipeline_v2_trial as t
    import pipeline_v2_trial_invoke as v
    import pipeline_v2_trial_failure as failure
    from song_assets.pipeline_v2_local_process import Limits,run_json
    rec=json.loads(rec_raw);s=rec["interval"];h=sha(rec_raw)
    ch=t.authorize(child,child_sha,path,read_blob=read_blob,admit=admit_child)
    need(canonical(rec)==rec_raw and ch["stage"]=="mix_cpu" and ch["recipe_sha256"]==h and
         ch["source"]["content_sha256"]==rec["source_sha256"] and sha(binding)==rec["binding_sha256"] and
         read_blob(h)==rec_raw and read_blob(sha(binding))==binding and rec["source_pins"]==pins() and
         rec["runtime"]==runtime() and scope_for(path,rec["source_sha256"],s["start_frame"],s["end_frame"])==s,
         "registered invocation drift")
    # Reconstruct actual binding from exact registry/evaluation/source bytes, not IDs alone.
    actual,bound=recipe(path,rec["source_sha256"],s["start_frame"],s["end_frame"],read_blob(rec["registry_sha256"]),rec["registry_sha256"],
        read_blob=read_blob,authorize_binding=lambda r:r==binding,authorize_recipe=verify_recipe)
    need(actual==rec_raw and bound==binding,"registered recipe drift")
    cost=ch["budget"];need(cost["gpu_bytes"]==cost["provider_calls"]==0,"local CPU scope")
    limits=Limits(min(cost["wall_seconds"],120),min(cost["host_bytes"],4*1024**3),
                  min(cost["output_bytes"],1024**2),4096);limits.check()
    result=[]
    def run():
        o=run_json([sys.executable,str(ROOT/WORKER),"worker",str(P(path).resolve()),rec_raw.decode()],cwd=ROOT,env=env,limits=limits)
        result.append(o);observe(o)
        if o["status"]!="DONE":raise failure.ProcessFailure(o)
        return o["payload"]
    def measure(payload):
        o=result[0]
        return dict(wall_seconds=o["wall_seconds_ceiling"],host_bytes=o["wait4_peak_rss_bytes"],gpu_bytes=0,
                    output_bytes=len(canonical(payload)),provider_calls=0)
    import unified
    from knowledge_consumption import integrity
    execution=[]
    def check_inputs(raw):
        if not verify_inputs(raw):return False
        execution.append(unified.identity(v.NAME,json.loads(raw)))
        return True
    def check_terminal(raw):
        term=json.loads(raw)
        if term["requested_state"]=="DONE":
            ev_raw=read_blob(term["evidence_sha256"])
            need(isinstance(ev_raw,bytes) and sha(ev_raw)==term["evidence_sha256"],"registered terminal evidence pin")
            ev=json.loads(ev_raw)
            need(canonical(ev)==ev_raw and set(ev)=={"identity","payload_sha256","observed"} and
                 ev["identity"]==execution[0] and ev["observed"]==term["observed"],"registered terminal evidence binding")
        return verify_terminal(raw) is True
    payload,terminal,ran=v.invoke(db,arm,anchor,child,child_sha,path,s,rec["source_pins"][WORKER],
                    [sha(binding),rec["registry_sha256"],*rec["evaluation_sha256"],rec["source_pins"][ASSET],rec["source_pins"][DEPENDENCY]],
                    {},expected_head,read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child,
                    admit_attempt=admit_attempt,verify_inputs=check_inputs,run=run,validate=lambda z:valid(z,rec),
                    measure=measure,publish_evidence=publish_evidence,verify_terminal=check_terminal)
    ev=json.loads(read_blob(json.loads(terminal)["evidence_sha256"]))
    need(ev["payload_sha256"]==integrity.digest(payload),"registered terminal payload drift")
    return payload,terminal,ran
if __name__=="__main__":
    need(len(sys.argv)==4 and sys.argv[1]=="worker","fixed worker entry")
    worker(P(sys.argv[2]),sys.argv[3].encode())
