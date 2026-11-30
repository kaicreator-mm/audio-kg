"""Bounded read-only completion verification and one-track execution for exact pilot runtimes.
No code/plan changes; do not use to override resource guards or authorize more tracks.
"""
import argparse,contextlib,hashlib,json,os,pathlib,re,sqlite3,subprocess,sys,time
P=pathlib.Path
MANIFESTS={'39efcf1b730a22ac35bbe3fe0c148d11a4729c0a938d579d36e6bbb626c94364','fc6757e561fab8c171dfccd8d8e038390745ff435bc4a51970dd692d4a2d6f8e'}
MANIFESTS.add('5fc7a57d02a0fc8462ac1674684883a439dfec69578234a406dee14c25d84687')
EXECUTION_MANIFEST='4c9187a9fbec6ced5392312eac578af770fc807057ef55f231609aea10d2d0b4'
MANIFESTS.add(EXECUTION_MANIFEST)
HEX=re.compile(r'[0-9a-f]{64}\Z')
def valid_hash(x):return isinstance(x,str) and HEX.fullmatch(x) is not None
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot_json(path):
    raw=P(path).read_bytes()
    def unique(pairs):
        obj={}
        for k,v in pairs:
            if k in obj:raise ValueError('duplicate JSON key')
            obj[k]=v
        return obj
    return hashlib.sha256(raw).hexdigest(),json.loads(raw,object_pairs_hook=unique)
def require_execution_manifest(manifest,verify_only):
    if not verify_only and manifest!=EXECUTION_MANIFEST:raise ValueError('historical runtime is verify-only')
def child_argv(u,x,root,manifest,profile_path,expected_path,pins):
    argv=[sys.executable,'-B',str(P(u.__file__)),'--root',str(root),'--profile',str(profile_path),'--manifest',str(manifest),'--mode','gpu','--date',x.date,'--gpu-root',x.gpu_root,'--asr',*x.asr,'--limit','1']
    if x.omni_root:argv+=['--omni-root',x.omni_root]
    return argv+['--manifest-sha256',pins[manifest],'--profile-sha256',pins[profile_path],
                 '--expected-content',str(expected_path),'--expected-content-sha256',pins[expected_path],
                 '--expected-plan',x.plan]
def load_runtime(path):
    p=P(path).resolve()
    if digest(p/'SHA256SUMS') not in MANIFESTS:raise ValueError('unqualified runtime manifest')
    for line in (p/'SHA256SUMS').read_text().splitlines():
        h,n=line.split('  ',1);f=(p/n).resolve()
        if not f.is_relative_to(p) or digest(f)!=h:raise ValueError('runtime file drift')
    sys.path.insert(0,str(p))
    import unified
    if P(unified.__file__).resolve()!=p/'unified.py':raise ValueError('runtime import drift')
    return unified
def run_controller(expected,inspect,invoke,idle,retries=3):
    """Callbacks must verify actual read-only DB, not reported stdout counts."""
    if type(retries)!=int or not 0<=retries<=5 or not 1<=len(expected)<=50:raise ValueError('controller bounds')
    expected=frozenset(expected); done=frozenset(inspect())
    if not done<=expected:raise ValueError('unexpected completion')
    attempts=0;busy=0
    while done!=expected:
        if attempts>=len(expected)+retries:raise RuntimeError('attempt budget exhausted')
        idle();attempts+=1
        code,transient=invoke()
        after=frozenset(inspect())
        if not done<=after<=expected or len(after-done)>1:raise ValueError('completion drift')
        if code==0:
            if len(after-done)!=1:raise RuntimeError('success without exactly one new completion')
            done=after;continue
        if transient and not after-done and busy<retries:
            busy+=1;continue
        raise RuntimeError('child failed; preserve evidence, no semantic retry')
    return {'status':'ALL_EXPLICIT_SOURCES_REPLAY_VERIFIED','completions':len(done),'invocations':attempts,'prestart_busy_retries':busy}
def classify(result):
    # Exact uncaught guard exception before a track was attempted; in-track
    # errors are caught by batch() and produce a FAILED JSON record instead.
    return result.returncode!=0 and not result.stdout.strip() and result.stderr.rstrip().endswith('RuntimeError: GPU_BUSY_OR_UNKNOWN')
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for v in ('runtime','root','profile','manifest','expected','gpu-root','plan','date'):a.add_argument('--'+v,required=True)
    a.add_argument('--omni-root');a.add_argument('--asr',nargs='+',choices=['whisper','omni'],required=True);a.add_argument('--retries',type=int,default=3);a.add_argument('--verify-only',action='store_true');x=a.parse_args()
    u=load_runtime(x.runtime);from knowledge_consumption import runtime
    require_execution_manifest(digest(P(x.runtime).resolve()/'SHA256SUMS'),x.verify_only)
    import acoustic,types
    root=P(x.root).resolve();manifest=P(x.manifest).resolve();profile_path=P(x.profile).resolve();expected_path=P(x.expected).resolve()
    snapshots={p:snapshot_json(p) for p in (manifest,profile_path,expected_path)}
    pins={p:s[0] for p,s in snapshots.items()}
    expected=snapshots[expected_path][1]
    if not isinstance(expected,dict) or not 1<=len(expected)<=50 or any(not valid_hash(k) or not valid_hash(v) for k,v in expected.items()):raise ValueError('expected source/content contract')
    profile=u.lp.validate(snapshots[profile_path][1]);k=runtime.load()
    ordered=u.validated_manifest(snapshots[manifest][1],profile)
    if set(expected)!={r['id'] for r in ordered}:raise ValueError('manifest/expected selection mismatch')
    if not profile['knowledge'] or not valid_hash(x.plan) or len(x.asr)!=len(set(x.asr)) or bool(x.omni_root)!=('omni' in x.asr):raise ValueError('invalid plan')
    cfg=u.plan_config(types.SimpleNamespace(mode='gpu',asr=x.asr,profile=profile,knowledge=k,gpu_root=P(x.gpu_root).resolve(),omni_root=P(x.omni_root).resolve() if x.omni_root else None))
    if u.identity('plan',cfg)!=x.plan:raise ValueError('exact plan mismatch')
    db=root/'observations.private.sqlite'
    def inspect():
        if any(digest(p)!=h for p,h in pins.items()):raise ValueError('private selection changed')
        if not db.is_file():return set()
        with contextlib.closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
            c.execute('BEGIN')
            if c.execute('pragma integrity_check').fetchall()!=[('ok',)]:raise ValueError('DB integrity failure')
            sources=dict(c.execute('select source_id,content_sha from source'))
            if any(expected.get(s)!=h for s,h in sources.items()):raise ValueError('actual content drift')
            rows=c.execute('select source_id,plan,content_sha from completion').fetchall()
            if any(p!=x.plan or expected.get(s)!=h for s,p,h in rows):raise ValueError('unexpected completion')
            done={s for s,p,h in rows}
            for s in done:
                if not u.verify_completion(c,s,x.plan,k,profile,'gpu',x.asr,cfg):raise ValueError('completion replay failed')
            return done
    def idle():
        ok=0
        for _ in range(30):
            ok=ok+1 if acoustic.gpu_idle() else 0
            if ok>=3:return
            time.sleep(2)
        raise RuntimeError('GPU not idle within bounded prestart wait')
    def invoke():
        argv=child_argv(u,x,root,manifest,profile_path,expected_path,pins)
        result=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=1800)
        # No raw child paths or transcript content sent to stdout.
        print(json.dumps({'child_exit':result.returncode,'prestart_busy':classify(result)}),flush=True)
        return result.returncode,classify(result)
    if x.verify_only:
        done=inspect()
        if done!=set(expected):raise RuntimeError('not all selected sources completed')
        print(json.dumps({'status':'ALL_EXPLICIT_SOURCES_REPLAY_VERIFIED','completions':len(done),'invocations':0}))
    else:
        import fcntl
        lockpath=root.parent/'manual-full.lock'
        with lockpath.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            print(json.dumps(run_controller(expected,inspect,invoke,idle,x.retries)),flush=True)
if __name__=='__main__':main()
