"""R04 separate static + supplement process experiment, synthetic reference.

Fresh nonaligned triads and known pulse grid; oracle gate is isolated from
the measured actual beat detector. No tuning or production qualification.
"""
import hashlib,json,math,os,pathlib,sys,tempfile,wave
import numpy as np
import unified
import sap_v2_contract as c
import pipeline_v2_intent as p
import pipeline_v2_trial as t
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as v
import pipeline_v2_trial_failure as failure
from song_assets.pipeline_v2_local_process import Limits,run_json
from knowledge_consumption import integrity
from music_algorithms import features,periodicity,rhythm,harmony

P=pathlib.Path; ROOT=P(__file__).resolve().parents[3]; WORKER=P(__file__).resolve()
R=22050; N=8*R; HOP=512
# Frozen independent synthesis reference. Neither chord answers nor oracle
# beats enter the static DSP; reference grid is only used for the isolated
# supplement-mechanism witness, not for a claim about detector accuracy.
REF=[(0,R//2,(0,"maj")),(R//2,3*R,(9,"min")),(3*R,11*R//2,(5,"maj")),(11*R//2,N,(7,"maj"))]
GRID=list(range(0,N,R//2))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(v,msg):c.need(v,msg)
def fixture(path):
    x=np.zeros(N,dtype=np.float64);rng=np.random.default_rng(2622026)
    for a,z,(root,kind) in REF:
        tt=np.arange(z-a)/R
        notes=[48+root,48+root+(4 if kind=="maj" else 3),55+root]
        tone=sum(amp*np.sin(2*np.pi*440*2**((m-69)/12)*tt) for amp,m in zip((.17,.13,.09),notes))
        x[a:z]+=tone*np.minimum(np.minimum(tt/.015,(len(tt)/R-tt)/.015),1)
    for q in GRID:
        k=min(500,N-q);x[q:q+k]+=.26*rng.normal(size=k)*np.exp(-np.arange(k)/70)
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(R);w.writeframes(np.round(np.clip(x,-.99,.99)*32767).astype("<i2").tobytes())

def score(rows):
    # Exact frame overlap with the separately frozen synthesis oracle.
    counts=dict(correct=0,wrong=0,abstain=0)
    for a,z,label in rows:
        for lo,hi,ref in REF:
            overlap=max(0,min(z,hi)-max(a,lo))
            counts["abstain" if label is None else "correct" if tuple(label)==ref else "wrong"]+=overlap
    need(sum(counts.values())==N,"reference score coverage")
    return counts

def check_rows(rows):
    return (isinstance(rows,list) and bool(rows) and rows[0][0]==0 and rows[-1][1]==N
        and all(type(a) is int and type(z) is int and 0<=a<z<=N and
            (label is None or isinstance(label,list) and len(label)==2 and type(label[0]) is int and 0<=label[0]<12 and label[1] in ("maj","min")) for a,z,label in rows)
        and all(a[1]==z[0] for a,z in zip(rows,rows[1:])))

def static(path,source_sha):
    need(c.file_sha(path)==source_sha,"source drift")
    with wave.open(str(path),"rb") as w:
        need((w.getframerate(),w.getnframes(),w.getnchannels(),w.getsampwidth())==(R,N,1,2),"fixture clock")
        x=np.frombuffer(w.readframes(N),dtype="<i2").astype("<f4")/32768
    chroma,beats,hop=features.observe(x,R,HOP);chroma=np.ascontiguousarray(chroma,dtype="<f4")
    peaks=periodicity.candidates(x[:,None],R)
    choice=rhythm.choose(dict(sample_rate_hz=R,frame_count=N,source_channels=1),beats,peaks)
    fixed=list(range(0,N,2*R))+[N]
    rows=harmony.predict_chords(chroma,list(zip(fixed,fixed[1:])),hop)
    return dict(stage="STATIC",source_sha256=source_sha,feature_sha256=sha(chroma.tobytes()),feature=chroma.tolist(),
        beat_candidates=beats,periodicity=peaks,actual_route=choice["route"],actual_reason=choice["reason"],rows=rows,
        shared_feature_calls=1,acceptedClaims=0)

def feature(z,source_sha):
    need(z["stage"]=="STATIC" and z["source_sha256"]==source_sha and z["shared_feature_calls"]==1,"static identity")
    a=np.asarray(z["feature"],dtype="<f4")
    need(a.shape==(12,1+N//HOP) and np.isfinite(a).all() and np.all(a>=0) and sha(a.tobytes())==z["feature_sha256"],"feature bytes")
    need(check_rows(z["rows"]),"static rows")
    return a

def supplement(z,source_sha,expected_static_sha):
    need(sha(c.canonical(z))==expected_static_sha,"static payload pin")
    a=feature(z,source_sha)
    # Exact independently generated grid for mechanism only. Actual detector
    # route is retained separately and not overwritten by this control.
    rule=rhythm.choose(dict(sample_rate_hz=R,frame_count=N,source_channels=1),GRID,[dict(bpm=120,autocorrelation=1.)])
    need(rule["route"]=="BEAT_SYNC_CQT","oracle gate")
    rows=harmony.predict_chords(a,rule["windows"],HOP)
    return dict(stage="SUPPLEMENT",source_sha256=source_sha,static_sha256=expected_static_sha,
        feature_sha256=z["feature_sha256"],route=rule["route"],grid_scope="CONSTRUCTED_ORACLE_ONLY",
        rows=rows,shared_feature_calls=0,acceptedClaims=0)

def run(root,evdir):
    path=root/"reference.wav";fixture(path);source_sha=c.file_sha(path)
    source=p.source_identity(path,source_sha,"R04-constructed-nonaligned-triads",{})
    scope=dict(track="mix",clock=dict(sample_rate_hz=R,frame_count=N,source_channels=1),start_frame=0,end_frame=N)
    store=root/"objects";store.mkdir()
    def put(raw):
        h=sha(raw);f=store/h
        if f.exists():need(f.read_bytes()==raw,"object drift")
        else:
            with f.open("xb") as out:out.write(raw);out.flush();os.fsync(out.fileno())
        return h
    def read(h):
        f=store/h
        return f.read_bytes() if f.is_file() else None
    import scoped_module_binding as binder
    import pipeline_v2_mix_features as mix
    d=ROOT/"docs/architecture/v020/sap-v2"
    loc=json.loads((d/"R04-EVIDENCE-LOCATORS.json").read_bytes())
    for h in loc["locators"]:need(put((evdir/h).read_bytes())==h,"evidence pin")
    fragments=[]
    for n in ("R02AI-MODULE-REGISTRY.json","R02AI-MODULE-REGISTRY-V2.json","P04-MODULE-REGISTRY.json","P04-MODULE-REGISTRY-V3.json"):
        raw=(d/n).read_bytes();fragments.append((raw,put(raw)))
    binding=binder.bind(fragments,list(mix.REQUIRED.items()),read_asset=lambda f:(ROOT/f).read_bytes(),
        read_evidence=read,authorize=lambda raw:json.loads(raw)["scope"]=="ADAPTATION_EVALUATION_ONLY")
    bh=put(binding);impl=put(WORKER.read_bytes())
    reference=put(c.canonical(dict(scope="CONSTRUCTED_ORACLE_ONLY",source_sha256=source_sha,clock=scope["clock"],chords=REF,grid=GRID)))
    auth=put(c.canonical(dict(scope="SYNTHETIC_LOCAL_ONLY",source_sha256=source_sha,issue="#262",claim=7459402397,experiment_revision=2,prior_failed_job="job_01M95ZSAAN00X656C1FFAG6TGW",reference_sha256=reference)))
    costs=[dict(wall_seconds=80,host_bytes=2*1024**3,gpu_bytes=0,output_bytes=262144,provider_calls=0),
           dict(wall_seconds=15,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=16384,provider_calls=0)]
    total={k:sum(z[k] for z in costs) for k in b.KEYS}
    children=[];recipes=[]
    for stage,cost in zip(("STATIC","SUPPLEMENT"),costs):
        rec=put(c.canonical(dict(stage=stage,scope=scope,source_sha256=source_sha,implementation_sha256=impl,binding_sha256=bh,
            reference_sha256=reference,grid_scope="CONSTRUCTED_ORACLE_ONLY" if stage=="SUPPLEMENT" else "ACTUAL_DETECTOR",
            per_file_limit=64*1024**2 if stage=="STATIC" else 4096,acceptedClaims=0)))
        recipes.append(rec)
        card=put(c.canonical(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",recipe_sha256=rec,source_sha256=source_sha,
            budget=cost,metrics=["exact frame reference score","bounded process resource","shared feature identity"],
            decision_rule="static actual detector; separate oracle-grid mechanism supplement; no production")))
        children.append(t.freeze(path,source,"mix_cpu",rec,card,auth,cost,read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==auth))
    # A third admitted child is predeclared solely for aggregate-budget denial.
    extra_rec=put(c.canonical(dict(stage="EXTRA_NEGATIVE",source_sha256=source_sha)))
    extra_card=put(c.canonical(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",recipe_sha256=extra_rec,source_sha256=source_sha,
        budget=costs[1],metrics=["aggregate denial"],decision_rule="must reject without process")))
    extra=t.freeze(path,source,"mix_cpu",extra_rec,extra_card,auth,costs[1],read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==auth)
    children.append(extra);recipes.append(extra_rec)
    hashes=[sha(x) for x in children]
    arm=c.canonical(dict(format=b.FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="R04-two-child-constructed-v2",
        authority_sha256=auth,children=hashes,budget=total))
    anchor=sha(arm);dbpath=root/"unified.sqlite";db=unified.open_db(dbpath);b.initialize(db)
    b.open_arm(db,arm,anchor,path,read_blob=read,admit_arm=lambda x:x==arm)
    env=dict(PYTHONPATH=os.environ["PYTHONPATH"],CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",PATH="/usr/bin:/bin",LANG="C.UTF-8",PYTHONDONTWRITEBYTECODE="1",
        NUMBA_CACHE_DIR=str(root/"numba"))
    obs=[];terms=[];payloads=[];prereq={};head=None;neg=[]
    def reject(fn,word):
        try:fn()
        except ValueError as e:need(word in str(e),str(e));neg.append(word)
        else:raise AssertionError(word)
    def call(i,expected,pr,verify_terminal,*,valid_input=True):
        prior=dict(pr)
        evidence=[bh,reference]
        inputs=v.inputs(arm,anchor,children[i],hashes[i],path,scope,impl,evidence,prior,
            read_blob=read,admit_arm=lambda x:x==arm,admit_child=lambda x:x==children[i])
        expected_raw=c.canonical(inputs);identity=unified.identity(v.NAME,inputs)
        def run_worker():
            need(i<2,"extra worker must not execute")
            cost=costs[i]
            args=[sys.executable,str(WORKER),"worker",str(path),source_sha,"static"] if i==0 else [sys.executable,str(WORKER),"worker",str(path),source_sha,"supplement",str(store/prior["static_payload"]),prior["static_payload"]]
            o=run_json(args,cwd=ROOT,env=env,limits=Limits(cost["wall_seconds"],cost["host_bytes"],cost["output_bytes"],64*1024**2 if i==0 else 4096))
            obs.append(o)
            if o["status"]!="DONE":raise failure.ProcessFailure(o)
            return o["payload"]
        def validate(z):
            if z.get("source_sha256")!=source_sha or z.get("acceptedClaims")!=0:return False
            if i==0:feature(z,source_sha);return True
            return i==1 and z["stage"]=="SUPPLEMENT" and z["static_sha256"]==prior["static_payload"] and z["feature_sha256"]==payloads[0]["feature_sha256"] and z["shared_feature_calls"]==0 and check_rows(z["rows"])
        def measure(z):
            o=obs[-1];return dict(wall_seconds=o["wall_seconds_ceiling"],host_bytes=o["wait4_peak_rss_bytes"],
                gpu_bytes=0,output_bytes=len(c.canonical(z)),provider_calls=0)
        def check_terminal(raw):
            term=json.loads(raw);e=read(term["evidence_sha256"])
            if not isinstance(e,bytes) or sha(e)!=term["evidence_sha256"]:return False
            if term["requested_state"]=="DONE":
                z=json.loads(e)
                if z["identity"]!=identity or z["observed"]!=term["observed"]:return False
            return verify_terminal(raw)
        result,term,ran=v.invoke(db,arm,anchor,children[i],hashes[i],path,scope,impl,evidence,prior,expected,
            read_blob=read,admit_arm=lambda x:x==arm,admit_child=lambda x:x==children[i],
            admit_attempt=lambda raw:json.loads(raw)["identity_sha256"]==identity,
            verify_inputs=lambda raw:valid_input and raw==expected_raw,run=run_worker,validate=validate,measure=measure,
            publish_evidence=put,verify_terminal=check_terminal)
        need(json.loads(read(json.loads(term)["evidence_sha256"]))["payload_sha256"]==integrity.digest(result),"terminal payload pin")
        return result,term,ran
    try:
        z,term,ran=call(0,None,{},lambda _:True);need(ran,"static executed")
        payloads.append(z);terms.append(term);head=json.loads(term)["reservation_sha256"]
        prereq=dict(static_payload=put(c.canonical(z)),static_terminal=put(term))
        reject(lambda:call(1,None,prereq,lambda _:True),"stale arm head")
        reject(lambda:call(1,head,prereq,lambda _:True,valid_input=False),"trial input authority")
        zz,term2,ran=call(1,head,prereq,lambda _:True);need(ran,"supplement executed")
        payloads.append(zz);terms.append(term2);last=json.loads(term2)["reservation_sha256"]
        reject(lambda:call(2,last,{},lambda _:True),"arm aggregate budget")
        need(len(obs)==2,"exact two processes")
        reject(lambda:supplement(dict(z,feature_sha256="0"*64),source_sha,prereq["static_payload"]),"static payload pin")
        db.close();db=unified.open_db(dbpath)
        need(call(0,None,{},lambda x:x==terms[0])==(z,terms[0],False),"static reopen")
        need(call(1,head,prereq,lambda x:x==terms[1])==(zz,terms[1],False),"supplement reopen")
        reject(lambda:call(1,head,prereq,lambda _:False),"trial not reusable")
        bad=dict(prereq,static_payload=put(c.canonical(dict(z,feature_sha256="0"*64))))
        reject(lambda:call(1,last,bad,lambda _:True,valid_input=False),"trial input authority")
        need(len(obs)==2 and db.execute("PRAGMA integrity_check").fetchone()[0]=="ok","ledger readback")
        rows=db.execute("SELECT sequence,receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(anchor,)).fetchall()
        need(len(rows)==2 and all(row[3]=="DONE" for row in rows),"two terminal rows")
        need(rows[0][1]==head and rows[1][1]==last and json.loads(rows[1][2])["previous_sha256"]==head,"chain")
        # Independent detector comparison: use matching tolerance without
        # substituting oracle grid into the actual decision.
        predicted=z["beat_candidates"];matched=set()
        for q in predicted:
            options=[(abs(q-g),i) for i,g in enumerate(GRID) if i not in matched and abs(q-g)<=round(.07*R)]
            if options:matched.add(min(options)[1])
        tp=len(matched)
        result=dict(scope="CONSTRUCTED_NONALIGNED_TRIADS_ORACLE_SUPPLEMENT_ONLY",source_sha256=source_sha,reference_sha256=reference,
            binding_sha256=bh,arm_sha256=anchor,static_payload_sha256=prereq["static_payload"],feature_sha256=z["feature_sha256"],
            actual_route=z["actual_route"],actual_reason=z["actual_reason"],oracle_route=zz["route"],
            actual_beat_counts=dict(reference=len(GRID),predicted=len(predicted),matched=tp,false_positive=len(predicted)-tp,false_negative=len(GRID)-tp),
            scores=dict(fixed=score(z["rows"]),oracle_supplement=score(zz["rows"])),native_frames=N,
            reserved=total,observed=[json.loads(x)["observed"] for x in terms],
            process_wall_seconds=[x["wall_seconds"] for x in obs],terminal_sha256=[sha(x) for x in terms],
            actual_process_calls=2,shared_feature_calls=1,cache_reopen_hits=2,negative_controls=neg,
            trigger_accuracy="ONE_CONSTRUCTED_CASE_ONLY",production_qualified=0,acceptedClaims=0)
        print("R04_TWO_CHILD_PASS",json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    except Exception:
        print("R04_TWO_CHILD_FAILURE",json.dumps(dict(processes=[dict(status=x["status"],exit=x["exit_code"],rss=x["wait4_peak_rss_bytes"]) for x in obs],
            states=db.execute("SELECT sequence,state FROM sap_v2_trial_reservation").fetchall())),flush=True)
        raise
    finally:db.close()

if __name__=="__main__":
    if sys.argv[1]=="worker":
        path=P(sys.argv[2]);s=sys.argv[3];need(c.file_sha(path)==s,"worker source")
        if sys.argv[4]=="static":z=static(path,s)
        else:
            raw=P(sys.argv[5]).read_bytes();need(sha(raw)==sys.argv[6],"static object drift")
            z=supplement(json.loads(raw),s,sys.argv[6])
        print(json.dumps(z,allow_nan=False,separators=(",",":")),flush=True)
    else:
        with tempfile.TemporaryDirectory(prefix="r04-two-child-") as d:run(P(d),P(sys.argv[1]))
