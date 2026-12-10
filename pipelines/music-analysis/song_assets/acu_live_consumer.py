"""E01 bounded live ACU consumer; fixed admitted synthetic source references only."""
import argparse,copy,hashlib,json,os,resource,shutil,stat,subprocess,sys,tempfile,time
from pathlib import Path
import acu_consumer as old
import acu_contract as acu
import technical_registry as reg
REPO=old.REPO
PREFIX="pipelines/music-analysis/"
DOC="docs/architecture/v020/v02/"
PINS={
"docs/architecture/v020/sap-v2/R04-UNIFIED-TECHNICAL-INDEX.json":"b101a2783695efd35c38826816e33e8f9b0a095f",
DOC+"r4.1/a03/TIMING-TECHNICAL-FRAGMENT.json":"da09dbebfc0f2f41140ca48c33f6dbe0ff5898f4",
DOC+"r4.2/b03/TECHNICAL-FRAGMENT.json":"0797cb10cca882e92986b144b941808438e1ece9",
DOC+"r4.2/c01/TECHNICAL-FRAGMENT.json":"ef7577efc5db769c008c1834d6e43b398c7ca219",
DOC+"r4.2/b01/TECHNICAL-FRAGMENT.json":"d762e48a15a218e3b11f0244142480141d785365",
DOC+"r4.2/b01/P1-TECHNICAL-FRAGMENT.json":"db65744ad9c899ef320c28c5817293e93d0fba36",
DOC+"r4.2/b02/TECHNICAL-FRAGMENT.json":"bb28abbd2713860a142d699177b9f0005fdd59ff",
DOC+"r4.2/b03/L1-EVIDENCE.json":"9efa87f81a87c3740020f9e75f6e0430f34993aa",
PREFIX+"music_algorithms/vocal_multi_timing.py":"bb432dca679954d14b15fe47f121ef78ed0c9b0c",
PREFIX+"music_algorithms/vocal_local_timing.py":"83b13dec3ce582b596270300cc42503ba91d521d",
PREFIX+"music_algorithms/test_vocal_multi_timing.py":"b4388dd0eca6877f027f0b3b85fc3bb3cc962d1c",
PREFIX+"song_assets/acu_consumer.py":"843252faedeed3e2a835e3dcb2eb5c90d49c2dbf",
PREFIX+"song_assets/acu_contract.py":"1aec06243ff45bed1f93a6e9457eb74d5259a6e1",
PREFIX+"song_assets/sap_v2_contract.py":"747f17ad74f34636687fc8657ca7226354ff6ff0",
"tools/music-analysis/research/technical_registry.py":"0e46e3d5fd5ee93ef40a62a48260412ddc0dfe9e"}
INDEX="d423ab7f934b14dba246ec8a197ddbd227dae1a8ed7f41eee7ea40db113cfce1"
EVIDENCE="e5b106252cc5825c898a99b3dc3c4dc9a78510f5664467c2231b9ee0270a538d"
CLAIM="E01:claim:7604346072"
SCOPE="R42_E01_L1_SYNTHETIC_ONLY"
ROUTE="b03-protected-wsola"
CAP="vocal.timing.edit"
PROTOCOL="2026-07-28"
FORMAT="audio-kg-acu-live/1"
N=192000;PCM_BYTES=N*4
ROWS={
"02":("9ab8c0ed08959d707353a139c31cd6b39a980ad2c5f8de800855d0893f87f3fe","9ab8c0ed08959d707353a139c31cd6b39a980ad2c5f8de800855d0893f87f3fe",[[24000,48000,48000,72000]]),
"03":("9ab8c0ed08959d707353a139c31cd6b39a980ad2c5f8de800855d0893f87f3fe","01f7994feae37ce6dd7fb6539b5e463e9b49a1d7d61d75d1dde41b971c02354d",[[24000,48000,49920,72000]]),
"05":("5c7e92fe9f28aa24a9377a16ab494b8e894daa9c43cdd7bc9f167d34a77e2076","00ef5f7180ce297702da20aa3a9f38b219c48e1890770f2fc0b8d449aab66a60",[[24000,48000,49920,72000],[72000,96000,94080,120000]])}
need=old.need
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read_pinned(root):
    data={}
    for p,h in PINS.items():
        raw=old.read(root,p);need(blob(raw)==h,"pinned bytes drift: "+p);data[p]=raw
    ev=data[DOC+"r4.2/b03/L1-EVIDENCE.json"];need(sha(ev)==EVIDENCE,"B03 evidence")
    e=json.loads(ev)
    for k,(s,o,w) in ROWS.items():
        r=next(x for x in e["rows"] if x["id"]==k)
        need(r["input_pcm_sha256"]==s and r["windows"]==w and r["candidate"]["receipt"]["render"]["output_sha256"]==o,"frozen source recipe")
    idx=json.loads(data[next(iter(PINS))])
    for p in list(PINS)[1:7]:
        f=json.loads(data[p]);verified=set()
        for v in f["records"]:
            for a in v.get("assets",[]):
                need(blob(old.read(root,a["path"]))==a["blob"],"registry asset drift")
                verified.add((a["path"],a["commit"],a["blob"]))
        idx=reg.extend_index(idx,f,base_sha256=reg.sha(reg.canonical(idx)),
            verify_git=lambda a:(a["path"],a["commit"],a["blob"]) in verified,verify_evidence=lambda *x:False,verify_qualification=lambda *x:False)
    need(len(idx["records"])==164 and len(idx["evaluations"])==32 and reg.sha(reg.canonical(idx))==INDEX,"registry closure")
    return idx
def modules(root):
    need(root==REPO,"trusted exact repository")
    sys.path.insert(0,str(root/PREFIX))
    import numpy as np
    from music_algorithms import vocal_multi_timing as m
    from music_algorithms import test_vocal_multi_timing as fixture
    need(np.__version__=="2.5.5","NumPy pin")
    return np,m,fixture
def worker(root,row):
    read_pinned(root);np,m,f=modules(root)
    src,expected,w=ROWS[row];x=f.signal(w);need(m.sha(x)==src,"source regeneration")
    binding=m.binding(x,w,True,CLAIM)
    y,r=m.render(x,w,protect=True,authority_ref=CLAIM,authorize=lambda q:q==binding)
    need(m.sha(x)==src and m.sha(y)==expected and len(y)==N,"actual PCM")
    sys.stdout.buffer.write(old.dumps(dict(receipt=r,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)).encode()+b"\n"+y.tobytes())
def limits():
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
def isolated(root,row,timeout):
    env=dict(os.environ)
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[k]="1"
    env["PYTHONDONTWRITEBYTECODE"]="1"
    start=time.monotonic()
    p=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker",row,"--admission",CLAIM],env=env,cwd=root,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,preexec_fn=limits,check=True)
    header,pcm=p.stdout.split(b"\n",1)
    need(len(header)<=old.MAX_MESSAGE and len(pcm)==PCM_BYTES and not p.stderr,"bounded worker output")
    q=old.decode(header);need(set(q)=={"receipt","rss_bytes"} and type(q["rss_bytes"]) is int and 0<q["rss_bytes"]<=1073741824,"worker resource")
    return pcm,q["receipt"],dict(wall_seconds=time.monotonic()-start,peak_rss_bytes=q["rss_bytes"],cpu_threads=1,gpu_bytes=0)
class Store:
    """Operator-owned private directory. Clients can address only exact content references."""
    def __init__(self,path):
        self.root=Path(path).resolve(strict=True)
        st=self.root.stat()
        need(self.root.is_dir() and st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700 and not Path(path).is_symlink(),"private store")
    def get(self,ref):
        need(type(ref) is str and old.HEX.fullmatch(ref) is not None,"output ref")
        p=self.root/ref
        need(p.is_dir() and not p.is_symlink(),"output missing")
        need(set(x.name for x in p.iterdir())=={"receipt.json","pcm.f32"},"output bundle")
        for q in p.iterdir():need(q.is_file() and not q.is_symlink(),"output regular file")
        raw=old.read(self.root,ref+"/receipt.json");need(len(raw)<=old.MAX_MESSAGE,"receipt bound")
        r=old.decode(raw);need(acu.digest(r)==ref,"receipt digest")
        pcm=old.read(self.root,ref+"/pcm.f32");need(len(pcm)==PCM_BYTES and sha(pcm)==r["output_sha256"],"output digest")
        return r,pcm
    def put(self,r,pcm,before_commit=None):
        ref=acu.digest(r);p=self.root/ref
        need(len(pcm)==PCM_BYTES and sha(pcm)==r["output_sha256"],"commit digest")
        if p.exists():
            need(self.get(ref)==(r,pcm),"existing immutable output");return ref
        need(len(list(self.root.iterdir()))<4,"store budget")
        stage=Path(tempfile.mkdtemp(prefix=".stage-",dir=self.root))
        try:
            for name,data in (("receipt.json",old.dumps(r).encode()),("pcm.f32",pcm)):
                with (stage/name).open("xb") as f:f.write(data)
            if before_commit is not None:before_commit()
            stage.rename(p)
        finally:
            if stage.exists():shutil.rmtree(stage)
        return ref
class Service:
    def __init__(self,root,store,admit=None,timeout=30,before_commit=None):
        self.root=Path(root).resolve(strict=True);need(self.root==REPO,"trusted root")
        self.index=read_pinned(self.root);self.np,self.m,self.f=modules(self.root)
        self.store=Store(store);self.admit=admit;self.timeout=timeout;self.before_commit=before_commit
        need(type(timeout) in (int,float) and 0<timeout<=30,"operator timeout")
        self.d=self.m.describe(self.index,CAP);self.desc=acu.descriptor(self.d)
    def request(self,row):
        src,_,w=ROWS[row];geo=dict(sample_rate_hz=48000,frame_count=N,source_channels=1)
        common=dict(source_sha256=src,pcm_sha256=src,clock=geo,clock_id=acu.clock_id(src,src,geo),start_frame=w[0][0],end_frame=w[-1][3],authority_ref=CLAIM)
        handles=dict(source=dict(role="source",kind="audio",artifact_sha256=src,lineage_sha256=EVIDENCE,**common),
            target=dict(role="target",kind="control",artifact_sha256=acu.digest(dict(row=row,windows=w,protect=True)),lineage_sha256=acu.digest(dict(pack="431@7604340437",row=row)),**common))
        return dict(descriptor_sha256=self.desc,implementation_pin=self.d["implementation_pin"],registry_sha256=INDEX,route=self.d["implementation_id"],mode="EVALUATION_ONLY",scope=SCOPE,artifacts=handles,parameters=dict(anchor_count=dict(unit="count",value=len(w)),protect_transients=dict(unit="flag",value=1)),evidence_refs=self.d["evidence_refs"],authority_ref=CLAIM,resources=copy.deepcopy(self.m.LIMITS))
    def permit(self,row,req):
        try:return callable(self.admit) and self.admit(row,copy.deepcopy(req)) is True
        except Exception:return False
    def plan(self,row,req):
        expected=self.request(row)
        return acu.plan(self.d,req,verify_registry=lambda d:d==self.d,
            verify_artifact=lambda role,h:h==expected["artifacts"][role],
            verify_evidence=lambda d,r:r==expected,check_applicability=lambda d,r:r==expected,
            authorize=lambda d,r:self.permit(row,r))
    def call(self,name,args=None):
        try:
            args={} if args is None else copy.deepcopy(args)
            need(name in old.OPERATIONS and type(args) is dict and len(old.dumps(args).encode())<=old.MAX_MESSAGE,"operation shape")
            if name=="search":
                need(set(args)=={"query"} and type(args["query"]) is str and 0<len(args["query"])<=128,"query")
                v=dict(matches=[dict(route=ROUTE,capability=CAP,scope=SCOPE)] if args["query"].strip().lower() in ("timing",CAP,"wsola","vocal timing") else [],next_operation="describe")
            elif name=="describe":
                need(set(args) in ({"route"},{"route","fixture"}) and args["route"]==ROUTE,"describe")
                v=dict(descriptor=self.d,descriptor_sha256=self.desc,scope=SCOPE,
                    sources=[dict(fixture=k,source_sha256=s,frames=N) for k,(s,_,_) in ROWS.items()])
                if "fixture" in args:v["request_template"]=self.request(args["fixture"])
            elif not args:v=dict(state="NO_CHANGE",run_status="NOT_RUN",quality_status="NOT_ASSESSED")
            else:
                keys={"route","fixture","source_sha256","request"}|({"output_ref"} if name=="evaluate" else set())
                need(set(args)==keys and args["route"]==ROUTE and args["fixture"] in ROWS,"decision fields")
                row=args["fixture"];src,expected,w=ROWS[row];need(args["source_sha256"]==src,"source reference")
                req=args["request"];p=self.plan(row,req)
                if name=="check":v=dict(plan=p,applicability=p["state"])
                elif name=="plan":v=p
                elif p["state"]!="EVALUATION_ONLY":v=dict(state=p["state"],plan=p,run_status="NOT_RUN",quality_status="NOT_ASSESSED")
                elif name=="execute":
                    try:
                        need(self.permit(row,req) and req==self.request(row),"execution admission")
                        pcm,r,metrics=isolated(self.root,row,self.timeout)
                        need(r["input_sha256"]==src and r["output_sha256"]==sha(pcm)==expected and r["input_frames"]==r["output_frames"]==N,"worker receipt")
                        if row=="02":
                            need(r["run_status"]=="NOT_RUN" and sha(pcm)==src,"identity")
                            v=dict(state="NO_CHANGE",plan=p,run_status="NOT_RUN",quality_status="NOT_ASSESSED",output_ref=None,worker=metrics)
                        else:
                            need(r["run_status"]=="RENDERED" and sha(pcm)!=src,"actual render")
                            rec=dict(scope=SCOPE,fixture=row,source_sha256=src,output_sha256=sha(pcm),plan_sha256=p["plan_sha256"],receipt=r)
                            ref=self.store.put(rec,pcm,self.before_commit)
                            v=dict(state="RENDERED",plan=p,run_status="RENDERED",quality_status="NOT_ASSESSED",output_ref=ref,output_sha256=sha(pcm),worker=metrics)
                    except (OSError,ValueError,KeyError,subprocess.SubprocessError,RuntimeError):
                        v=dict(state="ROLLED_BACK",plan=p,run_status="ROLLED_BACK",quality_status="NOT_ASSESSED",output_ref=None,reason="isolated execution or commit failed; no new output")
                else:
                    rec,pcm=self.store.get(args["output_ref"])
                    need(rec["fixture"]==row and rec["scope"]==SCOPE and rec["source_sha256"]==src and rec["output_sha256"]==expected and rec["plan_sha256"]==p["plan_sha256"],"receipt binding")
                    x=self.f.signal(w);need(self.m.sha(x)==src,"source regeneration")
                    y=self.np.frombuffer(pcm,dtype="<f4")
                    s=self.f.score(x,y,w,"target");ok=self.f.passes(s) and all(s["core_exact"])
                    quality=dict(output_ref=args["output_ref"],score=s,engineering_pass=bool(ok),natural_quality="NOT_ASSESSED")
                    report=dict(plan_sha256=p["plan_sha256"],run_status="RENDERED",quality_status="PASS" if ok else "FAIL",
                        run_receipt_sha256=acu.digest(rec),quality_receipt_sha256=acu.digest(quality))
                    v=dict(state="EVALUATED",plan=p,report=acu.result_contract(report,verify_run=lambda a:a==report,verify_quality=lambda a:a==report),quality=quality,new_render=False)
            return dict(format=FORMAT,operation=name,result=v,execution_authority=False,production_adoption=False,publication=False)
        except (ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError,OSError):
            return dict(format=FORMAT,operation=name if name in old.OPERATIONS else "unknown",result=old.error("invalid or unsupported live operation"),execution_authority=False,production_adoption=False,publication=False)
def rejected(v):return old.decision_state(v) in ("REJECTED","ROLLED_BACK")
def tools():
    s={"type":"string","enum":[ROUTE]};f={"type":"string","enum":list(ROWS)}
    common=dict(route=s,fixture=f,source_sha256={"type":"string","pattern":"^[0-9a-f]{64}$"},request={"type":"object"})
    def schema(p,required):return dict(type="object",properties=p,required=required,additionalProperties=False)
    out=[dict(name="search",description="Discover limited timing capability",inputSchema=schema({"query":{"type":"string","minLength":1,"maxLength":128}},["query"])),
         dict(name="describe",description="Exact descriptor, source references and optional request",inputSchema=schema(dict(route=s,fixture=f),["route"]))]
    for n in old.OPERATIONS[2:]:
        p=copy.deepcopy(common)
        if n=="evaluate":p["output_ref"]={"type":"string","pattern":"^[0-9a-f]{64}$"}
        z=schema(p,[]);z["oneOf"]=[{"maxProperties":0},{"required":list(p)}]
        out.append(dict(name=n,description={"check":"Check exact admission and applicability","plan":"Evaluation-only plan, no render permission","execute":"Run admitted synthetic source in isolated worker","evaluate":"Evaluate committed output by reference"}[n],inputSchema=z))
    return out
SERVER={"name":"audio-kg-acu-live","version":"0.1.0"}
META="io.modelcontextprotocol/"
def handle(service,msg):
    rid=msg.get("id") if type(msg) is dict else None
    def err(code,message,data=None):
        q=dict(code=code,message=message)
        if data is not None:q["data"]=data
        return dict(jsonrpc="2.0",id=rid if type(rid) in (str,int) else None,error=q)
    def ok(v):return dict(jsonrpc="2.0",id=rid,result=dict(resultType="complete",_meta={META+"serverInfo":SERVER},**v))
    if type(msg) is not dict or msg.get("jsonrpc")!="2.0" or type(msg.get("method")) is not str:return err(-32600,"Invalid Request")
    if "id" not in msg:return None
    if type(rid) not in (str,int):return err(-32600,"Invalid ID")
    p=msg.get("params");method=msg["method"]
    if type(p) is not dict or type(p.get("_meta")) is not dict:return err(-32602,"Missing request metadata")
    p=dict(p);meta=p.pop("_meta");version=meta.get(META+"protocolVersion")
    if type(version) is not str or type(meta.get(META+"clientCapabilities")) is not dict:return err(-32602,"Missing required metadata")
    if version!=PROTOCOL:return err(-32022,"Unsupported protocol version",dict(supported=[PROTOCOL],requested=version))
    if method=="server/discover" and not p:return ok(dict(supportedVersions=[PROTOCOL],capabilities={"tools":{}}))
    if method=="ping" and not p:return ok({})
    if method=="tools/list" and not p:return ok(dict(tools=tools()))
    if method=="tools/call" and set(p)<= {"name","arguments"} and type(p.get("name")) is str and p["name"] in old.OPERATIONS:
        v=service.call(p["name"],p.get("arguments",{}))
        return ok(dict(content=[dict(type="text",text=old.dumps(v))],structuredContent=v,isError=rejected(v)))
    if method in ("server/discover","ping","tools/list","tools/call"):return err(-32602,"Invalid params")
    return err(-32601,"Method not found")
def serve(service):
    while True:
        raw=sys.stdin.buffer.readline(old.MAX_MESSAGE+1)
        if not raw:return
        if len(raw)>old.MAX_MESSAGE:
            print(old.dumps(dict(jsonrpc="2.0",id=None,error=dict(code=-32600,message="Request bound"))),flush=True);return
        try:r=handle(service,old.decode(raw))
        except (ValueError,UnicodeError,RecursionError):r=dict(jsonrpc="2.0",id=None,error=dict(code=-32700,message="Parse error"))
        if r is not None:print(old.dumps(r),flush=True)
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--worker",choices=list(ROWS));a.add_argument("--store",type=Path);a.add_argument("--admission")
    a.add_argument("transport",nargs="?",choices=["call","mcp"]);a.add_argument("operation",nargs="?",choices=old.OPERATIONS)
    z=a.parse_args()
    if z.worker:
        need(z.store is None and z.admission==CLAIM and z.transport is None,"explicit fixed worker admission");worker(REPO,z.worker);return 0
    if z.store is None or z.transport is None:return 2
    # The operator launches the private process for this fixed synthetic claim.
    # Client JSON cannot set this admission or expand its predeclared rows.
    s=Service(REPO,z.store,admit=(lambda row,req:row in ROWS and req.get("authority_ref")==CLAIM) if z.admission==CLAIM else None)
    if z.transport=="mcp":serve(s);return 0
    if z.operation is None:return 2
    try:v=s.call(z.operation,old.decode(sys.stdin.buffer.read(old.MAX_MESSAGE+1)))
    except (ValueError,UnicodeError,RecursionError):return 2
    print(old.dumps(v));return 2 if rejected(v) else 0
if __name__=="__main__":raise SystemExit(main())

