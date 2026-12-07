"""Constructed steady-pulse P09 qualification only; actual detector gate.
Two independent bounded children, one shared feature computation.
Do not pass the synthesis reference grid to the detector or supplement.
"""
import json,pathlib,sys,tempfile,os,wave
import numpy as np
import unified,sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_trial as t
import pipeline_v2_intent as intent
import pipeline_v2_trial_invoke as inv
import pipeline_v2_trial_failure as failure
from pipeline_v2_local_process import run_json,Limits
from knowledge_consumption import integrity
from music_algorithms import features,periodicity,harmony
import p09_adaptive_mix as adaptive
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3];WORKER=P(__file__).resolve()
R=22050;N=12*R;HOP=512;CLOCK=dict(sample_rate_hz=R,frame_count=N,source_channels=1)
# Frozen design before execution: 100bpm steady pulse, 4 triads, no oracle fed to algorithm.
REF=[(0,3*R,(0,"maj")),(3*R,6*R,(9,"min")),(6*R,9*R,(5,"maj")),(9*R,N,(7,"maj"))]
GRID=list(range(0,N,3*R//5))
def fixture(path):
    x=np.zeros(N);rng=np.random.default_rng(2552026)
    for a,z,(root,kind) in REF:
        q=np.arange(z-a)/R
        x[a:z]+=.08*sum(np.sin(2*np.pi*440*2**((m-69)/12)*q) for m in (48+root,48+root+(4 if kind=="maj" else 3),55+root))
    for a in GRID:
        k=min(2205,N-a);q=np.arange(k)/R
        x[a:a+k]+=(.42*np.sin(2*np.pi*90*q)+.22*rng.normal(size=k))*np.exp(-q/.035)
    with wave.open(str(path),"wb") as w:w.setparams((1,2,R,N,"NONE","not compressed"));w.writeframes(np.rint(np.clip(x,-.99,.99)*32767).astype("<i2").tobytes())
def static(path,h):
    c.need(c.file_sha(path)==h,"P09 constructed source")
    with wave.open(str(path),"rb") as w:
        c.need((w.getframerate(),w.getnframes(),w.getnchannels(),w.getsampwidth())==(R,N,1,2),"P09 constructed clock")
        x=np.frombuffer(w.readframes(N),dtype="<i2").astype("<f4")/32768
    a,beats,hop=features.observe(x,R,HOP);a=np.ascontiguousarray(a,dtype="<f4");peaks=periodicity.candidates(x[:,None],R)
    bounds=list(range(0,N,2*R))+[N]
    return dict(stage="STATIC",source_sha256=h,clock=CLOCK,hop=hop,feature=a.tolist(),feature_sha256=b.sha(a.tobytes()),beat_candidates=beats,periodicity=peaks,rows=harmony.predict_chords(a,list(zip(bounds,bounds[1:])),hop),shared_feature_calls=1,acceptedClaims=0)
def score(rows):
    v=dict(correct=0,wrong=0,abstain=0)
    for a,z,label in rows:
        for lo,hi,ref in REF:
            v["abstain" if label is None else "correct" if tuple(label)==ref else "wrong"]+=max(0,min(z,hi)-max(a,lo))
    c.need(sum(v.values())==N,"P09 oracle coverage");return v
def run(root):
    path=root/"reference.wav";fixture(path);h=c.file_sha(path);source=intent.source_identity(path,h,"P09-constructed-pulse-100",{})
    store=root/"objects";store.mkdir()
    def put(raw):
        pin=b.sha(raw);f=store/pin
        if not f.exists():f.write_bytes(raw)
        c.need(f.read_bytes()==raw,"P09 constructed object");return pin
    def read(pin):return (store/pin).read_bytes()
    scope=dict(track="mix",clock=CLOCK,start_frame=0,end_frame=N)
    impl=put(WORKER.read_bytes());algorithm=put(P(adaptive.__file__).read_bytes())
    authority=put(c.canonical(dict(format="audio-kg-p09-constructed-strategy-authority/1",source_sha256=h,scope="CONSTRUCTED_ONLY_ACTUAL_DETECTOR_NOT_PRODUCTION",claim_comment=7464465721,acceptedClaims=0)))
    costs=[dict(wall_seconds=80,host_bytes=2*1024**3,gpu_bytes=0,output_bytes=262144,provider_calls=0),dict(wall_seconds=15,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=16384,provider_calls=0)]
    children=[]
    for kind,cost in zip(("STATIC","SUPPLEMENT"),costs):
        recipe=put(c.canonical(dict(kind=kind,source_sha256=h,scope=scope,worker=impl,algorithm=algorithm,trigger="ACTUAL_DETECTOR",acceptedClaims=0)))
        card=put(c.canonical(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",recipe_sha256=recipe,source_sha256=h,budget=cost,metrics=["actual trigger","bounded process","frame oracle score"],decision_rule="constructed only, no forced supplement")))
        children.append(t.freeze(path,source,"mix_cpu",recipe,card,authority,cost,read_blob=read,admit=lambda x:json.loads(x)["authority_sha256"]==authority))
    hashes=[put(v) for v in children]
    arm=c.canonical(dict(format=b.P09_FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="P09-constructed-steady-pulse-v1",authority_sha256=authority,children=hashes,budget={k:sum(v[k] for v in costs) for k in b.KEYS}))
    anchor=put(arm);dbpath=root/"unified.sqlite";db=unified.open_db(dbpath);b.initialize(db);b.open_arm(db,arm,anchor,path,read_blob=read,admit_arm=lambda x:x==arm)
    observed=[];payloads=[];terms=[];neg=[]
    def call(i,head,pr,expected=None):
        child=children[i];args=dict(read_blob=read,admit_arm=lambda x:x==arm,admit_child=lambda x:x==child)
        inp=inv.inputs(arm,anchor,child,hashes[i],path,scope,impl,[algorithm,authority],pr,**args);identity=unified.identity(inv.NAME,inp)
        def validate(z):
            if z["source_sha256"]!=h or z["acceptedClaims"]!=0:return False
            if i==0:
                a=np.asarray(z["feature"],dtype="<f4")
                return z["stage"]=="STATIC" and z["clock"]==CLOCK and a.shape==(12,1+N//HOP) and np.isfinite(a).all() and b.sha(a.tobytes())==z["feature_sha256"] and z["shared_feature_calls"]==1
            p=payloads[0];choice=adaptive.trigger(p,pr["static_payload"],authorize=lambda a,z:z==p)
            return z["stage"]=="SUPPLEMENT" and z["static_sha256"]==pr["static_payload"] and z["feature_sha256"]==p["feature_sha256"] and z["shared_feature_calls"]==0 and z["route"]==choice["route"]=="BEAT_SYNC_CQT" and z["reason"]==choice["reason"] and [[a,b] for a,b,label in z["rows"]]==choice["windows"] and all(label is None or (len(label)==2 and type(label[0]) is int and 0<=label[0]<12 and label[1] in ("maj","min")) for a,b,label in z["rows"]) and z["beat_truth"]==z["chord_truth"]=="NOT_ASSESSED"
        def gate(raw):
            if raw!=c.canonical(inp):return False
            if i==0:return True
            p=payloads[0];tt=terms[0]
            row=db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND receipt=?",(anchor,json.loads(tt)["reservation_sha256"])).fetchone()
            return row==("DONE",tt) and pr==dict(static_payload=b.sha(c.canonical(p)),static_terminal=b.sha(tt)) and adaptive.trigger(p,pr["static_payload"],authorize=lambda a,z:z==p)["route"]=="BEAT_SYNC_CQT"
        def run_worker():
            cmd=[sys.executable,str(WORKER),"worker",str(path),h,str(i)]
            if i:cmd += [str(store/pr["static_payload"]),pr["static_payload"]]
            o=run_json(cmd,cwd=ROOT,env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1"),limits=Limits(costs[i]["wall_seconds"],costs[i]["host_bytes"],1024**2,64*1024**2))
            observed.append(o)
            if o["status"]!="DONE":raise failure.ProcessFailure(o)
            return o["payload"]
        def measure(z):
            o=observed[-1];return dict(wall_seconds=o["wall_seconds_ceiling"],host_bytes=o["wait4_peak_rss_bytes"],gpu_bytes=0,output_bytes=len(c.canonical(z)),provider_calls=0)
        def terminal(raw):
            q=json.loads(raw);ev=json.loads(read(q["evidence_sha256"]))
            return (expected is None or raw==expected) and (q["requested_state"]!="DONE" or ev["identity"]==identity and ev["observed"]==q["observed"])
        result,term,ran=inv.invoke(db,arm,anchor,child,hashes[i],path,scope,impl,[algorithm,authority],pr,head,**args,
            admit_attempt=lambda raw:json.loads(raw)["identity_sha256"]==identity,verify_inputs=gate,run=run_worker,validate=validate,measure=measure,publish_evidence=put,verify_terminal=terminal)
        c.need(json.loads(read(json.loads(term)["evidence_sha256"]))["payload_sha256"]==integrity.digest(result),"P09 adaptive terminal payload pin")
        return result,term,ran
    try:
        p,tt,ran=call(0,None,{});c.need(ran,"P09 actual baseline");payloads.append(p);terms.append(tt)
        pr=dict(static_payload=put(c.canonical(p)),static_terminal=put(tt));head=json.loads(tt)["reservation_sha256"]
        choice=adaptive.trigger(p,pr["static_payload"],authorize=lambda a,z:z==p)
        eligible=choice["route"]=="BEAT_SYNC_CQT"
        if eligible:
            q,t2,ran=call(1,head,pr);c.need(ran,"P09 actual supplement");payloads.append(q);terms.append(t2)
        else:
            try:call(1,head,pr)
            except ValueError as e:c.need("input authority" in str(e),"P09 no-trigger refusal");neg.append("no_trigger")
            else:raise AssertionError("untriggered supplement")
        db.close();db=unified.open_db(dbpath)
        c.need(call(0,None,{},terms[0])==(p,tt,False),"P09 static reopen")
        if eligible:c.need(call(1,head,pr,terms[1])==(payloads[1],terms[1],False),"P09 supplement reopen")
        c.need(len(observed)==len(payloads)==db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE arm=? AND state='DONE'",(anchor,)).fetchone()[0],"P09 actual process count")
        print("P09_ADAPTIVE_ACTUAL",json.dumps(dict(source_sha256=h,scope="CONSTRUCTED_STEADY_PULSE_ACTUAL_DETECTOR_ONLY",clock=CLOCK,route=choice["route"],reason=choice["reason"],beats=len(p["beat_candidates"]),periodicity=p["periodicity"],
            static_score=score(p["rows"]),supplement_score=score(payloads[1]["rows"]) if eligible else None,shared_feature_calls=1,actual_process_calls=len(observed),reopen_hits=len(payloads),negative_controls=neg,
            observed=[json.loads(v)["observed"] for v in terms],terminal_sha256=[b.sha(v) for v in terms],arm_sha256=anchor,feature_sha256=p["feature_sha256"],acceptedClaims=0),sort_keys=True),flush=True)
    finally:db.close()
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="worker":
        path=P(sys.argv[2]);h=sys.argv[3];c.need(c.file_sha(path)==h,"P09 constructed source pin")
        if sys.argv[4]=="0":z=static(path,h)
        else:
            raw=P(sys.argv[5]).read_bytes();a=sys.argv[6];z=adaptive.supplement(json.loads(raw),a,authorize=lambda pin,p:pin==a and p["source_sha256"]==h and b.sha(raw)==a)
        print(json.dumps(z,allow_nan=False,separators=(",",":")),flush=True)
    else:
        with tempfile.TemporaryDirectory(prefix="p09-adaptive-") as d:run(P(d))
