"""#485 isolated generated-PCM research adapter; not a production endpoint."""
import copy, hashlib, json, os, pathlib, resource, select, subprocess, sys, time
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(HERE.parent),str(HERE.parent.parent)]
import acu_live_consumer as live
import acu_live_cancel as cancel
import acu_contract as acu
from acu_live_cancel import Lifecycle
CLAIM="485:claim:7667093412"
SCOPE="R45_485_GENERATED_RESEARCH_ONLY"
RUNTIME=dict(python="3.13.18",numpy="2.3.5",scipy="1.17.0")
N=live.N
RATE=48000
BUDGET=dict(cpu_threads=1,gpu_bytes=0,memory_bytes=1073741824,disk_bytes=134217728,timeout_seconds=30)
PFX="pipelines/music-analysis/"
DOC="docs/architecture/v020/v02/r4.2/"
PINS={
 PFX+"song_assets/acu_live_consumer.py":"364652850393e7a35c4bc638942ed708e519a716",
 PFX+"song_assets/acu_live_cancel.py":"78bdc5854234145e5ff47eee0af775122ad6bae0",
 PFX+"song_assets/acu_consumer.py":"843252faedeed3e2a835e3dcb2eb5c90d49c2dbf",
 PFX+"song_assets/acu_contract.py":"1aec06243ff45bed1f93a6e9457eb74d5259a6e1",
 PFX+"song_assets/sap_v2_contract.py":"747f17ad74f34636687fc8657ca7226354ff6ff0",
 PFX+"song_assets/acu_timing_readback.py":"7d0f4a26f375bb158fd96e45aa6a52c3f9ccdecd",
 PFX+"song_assets/r4_r5_consumption.py":"622dc226d391b61484511ffee02316213b0aa15e",
 PFX+"music_algorithms/__init__.py":"a32c2fb9c0ebb5720e912e3675d78906f9560b59",
 "tools/music-analysis/research/technical_registry.py":"0e46e3d5fd5ee93ef40a62a48260412ddc0dfe9e",
 PFX+"music_algorithms/vocal_multi_timing.py":"bb432dca679954d14b15fe47f121ef78ed0c9b0c",
 PFX+"music_algorithms/vocal_local_timing.py":"83b13dec3ce582b596270300cc42503ba91d521d",
 PFX+"music_algorithms/vocal_local_pitch_edit.py":"b664eb38d45cd7e23b8ea78156070204b2c02b71",
 DOC+"b01/TECHNICAL-FRAGMENT.json":"d762e48a15a218e3b11f0244142480141d785365",
 DOC+"b03/TECHNICAL-FRAGMENT.json":"0797cb10cca882e92986b144b941808438e1ece9"}
ROUTES={"timing":("b03","IMPL-R42-B03-MULTI-WSOLA","vocal.timing.edit"),
        "pitch":("b01","IMPL-R42-B01-LOCAL-PSOLA","vocal.pitch.shift")}
need=live.need
def pinned():
    for path,sha in PINS.items():
        need(live.blob(live.old.read(ROOT,path))==sha,"source pin: "+path)
def descriptor(route):
    need(route in ROUTES,"unknown route")
    fam,ident,cap=ROUTES[route]
    raw=live.old.read(ROOT,DOC+fam+"/TECHNICAL-FRAGMENT.json")
    fragment=json.loads(raw)
    impl=next(x for x in fragment["records"] if x["id"]==ident)
    capability=next(x for x in fragment["records"] if x["kind"]=="CAPABILITY" and x["title"]==cap)
    need(impl["state"]==capability["state"]=="LIMITED" and ident+"@1" in capability["refs"]["implementations"],"limited fragment")
    return dict(format=acu.FORMAT,capability_id=cap,contract_version="0.1.0",
        implementation_id=ident+"@1",implementation_version="1.0.0",
        implementation_pin=acu.digest(impl),registry_sha256=live.sha(raw),
        qualification_ref=fam.upper()+":L1",qualification_state="LIMITED",
        problem="Bounded generated-source reference/control adapter",
        when="485 explicit synthetic source/route grant",not_when="real songs, natural quality, production",
        input_roles=["source","reference","target"],output_kind="audio",
        parameters={"edit":dict(unit="flag",minimum=1,maximum=1,default=1)},
        applicability_refs=[fam.upper()+":L1"],license_ref="485:generated",
        requirements_ref="485:cpu-py3.13.18-numpy2.3.5-scipy1.17.0",evidence_refs=[fam.upper()+":L1","485:claim"],
        experience_refs=["485:U1-U5"],latency_policy="MEASURED",
        clock_policy="EXPLICIT_MAP" if route=="timing" else "IDENTITY",
        budget_limits=copy.deepcopy(BUDGET),bypass_policy="NO_CHANGE")
def sha(b):return hashlib.sha256(b).hexdigest()
def clock(digest):
    geo=dict(sample_rate_hz=RATE,frame_count=N,source_channels=1)
    return geo,acu.clock_id(digest,digest,geo)
def handle(role,digest,start,end,artifact=None,lineage=None):
    geo,clock_id=clock(digest)
    return dict(role=role,kind="control" if role=="target" else "audio",
        artifact_sha256=artifact or digest,source_sha256=digest,pcm_sha256=digest,
        clock=geo,clock_id=clock_id,start_frame=start,end_frame=end,
        lineage_sha256=lineage or digest,authority_ref=CLAIM)
def request(route,source,guide,control):
    d=descriptor(route); a,b=control["span"]
    return dict(descriptor_sha256=acu.descriptor(d),implementation_pin=d["implementation_pin"],
        registry_sha256=d["registry_sha256"],route=d["implementation_id"],
        mode="EVALUATION_ONLY",scope=SCOPE,artifacts={
        "source":handle("source",source,a,b),
        "reference":handle("reference",guide,0,N),
        "target":handle("target",source,a,b,acu.digest(control),control["score_sha256"])},
        parameters={"edit":dict(unit="flag",value=1)},evidence_refs=d["evidence_refs"],
        authority_ref=CLAIM,resources=copy.deepcopy(BUDGET))
def ticks_to_frames(tick,ppq,tempo):
    need(type(tick) is int and 0<=tick<=1000000 and type(ppq) is int and 0<ppq<=9600,"score timebase")
    need(type(tempo) is list and 1<=len(tempo)<=64 and tempo[0][0]==0,"tempo map")
    total=0; last=-1
    for i,(t,us) in enumerate(tempo):
        need(type(t) is int and t>last and type(us) is int and 10000<=us<=10000000,"tempo entry")
        end=min(tick,tempo[i+1][0] if i+1<len(tempo) else tick)
        if end>t:total+=(end-t)*us*RATE
        last=t
    den=ppq*1000000
    return (total+den//2)//den
def data_path(directory,digest):
    need(live.old.HEX.fullmatch(digest) is not None,"content address")
    p=directory/(digest+".f32")
    need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(directory),"source file")
    return p
def read_pcm(directory,digest):
    import numpy as np
    with data_path(directory,digest).open("rb") as f:
        raw=f.read(live.PCM_BYTES+1)
    need(len(raw)==live.PCM_BYTES and sha(raw)==digest,"PCM pin")
    x=np.frombuffer(raw,dtype="<f4")
    need(np.isfinite(x).all() and np.max(np.abs(x))<=1,"PCM range")
    return x
def validate_control(route,req,control):
    need(req["authority_ref"]==CLAIM and req["scope"]==SCOPE,"claim/scope")
    need(control["runtime"]==RUNTIME,"runtime scope")
    a=req["artifacts"]; src=a["source"]; ref=a["reference"]; tgt=a["target"]
    need(control["route"]==route and control["source_sha256"]==src["pcm_sha256"] and
        control["guide_sha256"]==ref["pcm_sha256"] and control["clock_id"]==src["clock_id"],"reference/source clock")
    need(control["score_sha256"]==acu.digest(control["score"]) and
         tgt["artifact_sha256"]==acu.digest(control) and tgt["lineage_sha256"]==control["score_sha256"],"control lineage")
    ids=[control[k] for k in ("source_sha256","guide_sha256","score_sha256","scoring_sha256")]
    need(len(set(ids))==4 and all(live.old.HEX.fullmatch(x) for x in ids),"role leakage")
    need(control["scoring_family"] not in (control["guide_family"],control["score_family"]),"scoring family")
    lo,hi=control["span"]
    need(type(lo) is int and type(hi) is int and 0<=lo<hi<=N and
         [src["start_frame"],src["end_frame"]]==[lo,hi] and
         [tgt["start_frame"],tgt["end_frame"]]==[lo,hi],"support")
    need(req==request(route,src["pcm_sha256"],ref["pcm_sha256"],control),"request pin")
    return lo,hi
def f0(x):
    import numpy as np
    a=np.asarray(x,dtype=float); nfft=262144
    z=np.abs(np.fft.rfft(a*np.hanning(len(a)),nfft))
    lo,hi=int(80*nfft/RATE),int(500*nfft/RATE)
    k=lo+int(np.argmax(z[lo:hi])); l,m,r=np.log(np.maximum(z[k-1:k+2],1e-30))
    offset=.5*(l-r)/(l-2*m+r)
    return (k+offset)*RATE/nfft
def worker(directory,route,req,control):
    live.limits()
    pinned()
    import numpy as np
    import scipy
    need(dict(python=".".join(map(str,sys.version_info[:3])),numpy=np.__version__,scipy=scipy.__version__)==RUNTIME,"runtime pin")
    lo,hi=validate_control(route,req,control)
    x=read_pcm(directory,control["source_sha256"])
    guide=read_pcm(directory,control["guide_sha256"])
    score=control["score"]
    # Real child process has resolved the source, grant-bound request and control.
    sys.stdout.buffer.write(b"RENDER_STARTED\n");sys.stdout.buffer.flush()
    if route=="timing":
        from music_algorithms import vocal_multi_timing as dsp
        dst=ticks_to_frames(score["tick"],score["ppq"],score["tempo"])
        w=[[lo,score["source_anchor"],dst,hi]]
        bind=dsp.binding(x,w,True,CLAIM)
        y,r=dsp.render(x,w,protect=True,authority_ref=CLAIM,authorize=lambda q:q==bind)
    elif route=="pitch":
        from music_algorithms import vocal_local_pitch_edit as dsp
        cents=score["cents"]
        gf=f0(guide[24000:72000])
        residual=1200*np.log2(gf/score["guide_nominal_hz"])
        need(abs(residual-cents)<=5,"reference residual not supported")
        y,r=dsp.edit_local_pitch(x,control["marks"],cents,explicit_dev=True)
        r["guide_measured_hz"]=float(gf);r["guide_relative_cents"]=float(residual)
    else:raise ValueError("route")
    need(len(y)==N and sha(x.tobytes())==control["source_sha256"] and
         np.array_equal(x[:lo],y[:lo]) and np.array_equal(x[hi:],y[hi:]),"protected PCM")
    need(np.isfinite(y).all() and np.max(np.abs(y))<=1 and not np.array_equal(x,y),"changed finite output")
    metrics=dict(rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                 cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime)
    header=live.old.dumps(dict(receipt=r,metrics=metrics)).encode()
    sys.stdout.buffer.write(header+b"\n"+y.tobytes());sys.stdout.buffer.flush()
def isolated(directory,route,req,control,lifecycle,metrics,on_started=None):
    # Adapt the fixed E01 worker entry only. Reuse its limits and Lifecycle; no shell.
    lifecycle.check()
    env=dict(os.environ)
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[k]="1"
    env["CUDA_VISIBLE_DEVICES"]="";env["PYTHONDONTWRITEBYTECODE"]="1"
    start=time.monotonic()
    p=subprocess.Popen([sys.executable,str(pathlib.Path(__file__).resolve()),"--worker",str(directory),route],
                       env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
    metrics["pid"]=p.pid; metrics["worker_started"]=True
    try:
        p.stdin.write(live.old.dumps(dict(request=req,control=control)).encode());p.stdin.close();p.stdin=None
        while True:
            lifecycle.check()
            need(time.monotonic()-start<30,"worker timeout before render")
            if select.select([p.stdout],[],[],.05)[0]:
                marker=p.stdout.readline();break
        need(marker==b"RENDER_STARTED\n","worker refused before render")
        metrics["render_started"]=True;metrics["alive_at_start"]=p.poll() is None
        if on_started:on_started(p,lifecycle)
        while True:
            lifecycle.check();need(time.monotonic()-start<30,"worker timeout")
            try:out,err=p.communicate(timeout=.05);break
            except subprocess.TimeoutExpired:continue
        lifecycle.check()
        if p.returncode:
            metrics["worker_error"]=err.decode(errors="replace")[-1500:]
            raise ValueError("worker DSP failure")
        header,pcm=out.split(b"\n",1)
        q=live.old.decode(header)
        need(not err and len(pcm)==live.PCM_BYTES and 0<q["metrics"]["rss_bytes"]<=BUDGET["memory_bytes"],"worker output/bound")
        metrics.update(q["metrics"]);return pcm,q["receipt"]
    finally:
        if p.poll() is None:
            p.terminate()
            try:p.communicate(timeout=.25)
            except subprocess.TimeoutExpired:p.kill();p.communicate()
        p.wait();metrics["worker_exit"]=p.returncode;metrics["reaped"]=p.poll() is not None
        metrics["wall_seconds"]=time.monotonic()-start
        for s in (p.stdout,p.stderr):
            if s:s.close()
class SourceService(live.Service):
    """Research subclass: real inherited plan and Store, fixed geometry only."""
    def __init__(self,route,directory,store,grants):
        pinned();self.route=route;self.directory=pathlib.Path(directory).resolve(strict=True)
        self.d=descriptor(route);self.desc=acu.descriptor(self.d);self.store=live.Store(store)
        self.grants=copy.deepcopy(grants);self.enabled=True
    def request(self,row):
        return copy.deepcopy(self.grants[row]["request"])
    def permit(self,row,req):
        return self.enabled and row in self.grants and req==self.grants[row]["request"]
    def execute(self,row,req,*,lifecycle=None,before_commit=None,on_started=None):
        lifecycle=lifecycle or Lifecycle();metrics={};expected_ref=None
        try:
            pinned();p=self.plan(row,req)
            if p["state"]!="EVALUATION_ONLY":
                return dict(status=p["state"],reason=p["reason"],metrics=metrics)
            need(self.permit(row,req),"admission")
            control=copy.deepcopy(self.grants[row]["control"])
            lo,hi=validate_control(self.route,req,control)
            x=read_pcm(self.directory,control["source_sha256"])
            read_pcm(self.directory,control["guide_sha256"])
            pcm,receipt=isolated(self.directory,self.route,req,control,lifecycle,metrics,on_started)
            need(sha(x.tobytes())==control["source_sha256"],"immutable A")
            need(pcm[:4*lo]==x.tobytes()[:4*lo] and pcm[4*hi:]==x.tobytes()[4*hi:],"protected outside")
            output=sha(pcm)
            rec=dict(scope=SCOPE,route=self.route,source_sha256=control["source_sha256"],output_sha256=output,
                     source_clock_id=control["clock_id"],output_clock_id=clock(control["source_sha256"])[1] if output==control["source_sha256"] else acu.clock_id(control["source_sha256"],output,clock(control["source_sha256"])[0]),
                     plan_sha256=p["plan_sha256"],reference_sha256=control["guide_sha256"],score_sha256=control["score_sha256"],
                     scoring_sha256=control["scoring_sha256"],support=[lo,hi],receipt=receipt)
            expected_ref=acu.digest(rec)
            ref=self.store.put(rec,pcm,before_commit,lifecycle)
            need(self.store.get(ref)==(rec,pcm),"actual Store readback")
            return dict(status="RENDERED",output_ref=ref,receipt=rec,metrics=metrics)
        except (ValueError,TypeError,KeyError,AttributeError,OSError,RuntimeError,subprocess.SubprocessError) as e:
            # A failure after atomic publication is not a rollback. Never erase a
            # possibly committed immutable bundle to hide a readback failure.
            if expected_ref is not None and (self.store.root/expected_ref).exists():
                return dict(status="FAILED",reason=str(e),metrics=metrics,
                            possible_committed_ref=expected_ref,reconciliation_required=True)
            return dict(status="ROLLED_BACK" if metrics.get("worker_started") else "REJECTED",reason=str(e),metrics=metrics)
if __name__=="__main__":
    need(len(sys.argv)==4 and sys.argv[1]=="--worker" and sys.argv[3] in ROUTES,"fixed worker CLI")
    j=live.old.decode(sys.stdin.buffer.read(live.old.MAX_MESSAGE+1))
    worker(pathlib.Path(sys.argv[2]).resolve(strict=True),sys.argv[3],j["request"],j["control"])
