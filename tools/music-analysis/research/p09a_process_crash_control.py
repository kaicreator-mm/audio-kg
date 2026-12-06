"""Real process-death control for P09A existing SQLite invocation.
Synthetic PCM and fixture authority only. No production or real budget enforcement.
"""
import json,math,os,pathlib,resource,subprocess,sys,tempfile,time
import numpy as np
import unified
import pipeline_v2_trial as t
import pipeline_v2_intent as p
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as v
import sap_v2_contract as c

def fixture(root):
    path=root/"synthetic.f32"
    if not path.exists():path.write_bytes(np.sin(2*np.pi*440*np.arange(16000)/16000).astype("<f4").tobytes())
    source=p.source_identity(path,b.sha(path.read_bytes()),"synthetic-crash-control",{})
    blobs={}
    def put(raw):
        h=b.sha(raw);blobs[h]=raw;return h
    authority=put(b"fixture authority crash test");impl=put(b"fixture actual FFT method")
    ev=put(b"synthetic native clock 16000")
    cost=dict(wall_seconds=10,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=1024,provider_calls=0)
    def child(label):
        recipe=put(c.canonical({"recipe":label}))
        card=put(c.canonical(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",recipe_sha256=recipe,
                source_sha256=source["content_sha256"],budget=cost,metrics=["peak frequency"],decision_rule="fixture")))
        return t.freeze(path,source,"mix_cpu",recipe,card,authority,cost,read_blob=blobs.get,admit=lambda _:True)
    children=[child(x) for x in ("fft-primary","fft-supplement","fft-third")]
    raw=c.canonical(dict(format=b.FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="fixture-crash",
                authority_sha256=authority,children=[b.sha(x) for x in children],budget={k:2*n for k,n in cost.items()}))
    anchor=b.sha(raw);db=unified.open_db(root/"unified.sqlite");b.initialize(db)
    b.open_arm(db,raw,anchor,path,read_blob=blobs.get,admit_arm=lambda _:True)
    scope=dict(track="mix",clock=dict(sample_rate_hz=16000,frame_count=16000,source_channels=1),start_frame=0,end_frame=16000)
    start=[0.]
    def run():
        # Actual durable side-effect count for detecting redispatch across processes.
        with (root/"calls.log").open("ab") as f:f.write(b"FFT\n");f.flush();os.fsync(f.fileno())
        start[0]=time.monotonic()
        return {"peak_hz":int(np.argmax(np.abs(np.fft.rfft(np.fromfile(path,dtype="<f4")))))}
    def measure(payload):return dict(wall_seconds=math.ceil(time.monotonic()-start[0]),host_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                                    gpu_bytes=0,output_bytes=len(c.canonical(payload)),provider_calls=0)
    args=dict(read_blob=blobs.get,admit_arm=lambda _:True,admit_child=lambda _:True,admit_attempt=lambda _:True,
        verify_inputs=lambda _:True,run=run,validate=lambda x:x=={"peak_hz":440},measure=measure,publish_evidence=put,verify_terminal=lambda _:True)
    def invoke(ch,head,**kw):
        return v.invoke(db,raw,anchor,ch,b.sha(ch),path,scope,impl,[ev],{},head,**dict(args,**kw))
    return db,raw,anchor,path,children,put,blobs,invoke

def worker(root):
    db,raw,anchor,path,children,put,blobs,invoke=fixture(root)
    # Hard exit AFTER unified.stage has actually committed and read back,
    # but BEFORE observed measurement/terminal receipt exists.
    invoke(children[0],None,measure=lambda _:os._exit(73))
    raise AssertionError("injected process death not reached")

def run(root):
    child=subprocess.run([sys.executable,__file__,"worker",str(root)],capture_output=True,timeout=30)
    assert child.returncode==73,(child.returncode,child.stderr.decode(errors="replace")[-800:])
    db,raw,anchor,path,children,put,blobs,invoke=fixture(root)
    def calls():return (root/"calls.log").read_bytes().count(b"FFT\n")
    def stages():return db.execute("SELECT count(*) FROM stage WHERE name=?",(v.NAME,)).fetchone()[0]
    row=db.execute("SELECT identity,receipt,state,terminal FROM sap_v2_trial_reservation WHERE arm=?",(anchor,)).fetchone()
    identity,head,state,terminal=row
    assert state=="RESERVED" and terminal is None and calls()==stages()==1
    def rejected(fn,phrase):
        try:fn()
        except ValueError as e:
            assert phrase in str(e),(phrase,str(e));return str(e)
        raise AssertionError("expected rejection "+phrase)
    first=rejected(lambda:invoke(children[0],None),"trial not reusable")
    assert calls()==stages()==1
    # Do not manufacture a DONE measurement. An explicit owning-controller
    # fixture interruption receipt conservatively retains the charge.
    evidence=c.canonical(dict(identity=identity,status="INTERRUPTED",exit_code=73,observed=None,stage_committed=True))
    term=b.finish(db,raw,anchor,path,identity,head,"INTERRUPTED",None,put(evidence),
                  read_blob=blobs.get,admit_arm=lambda _:True,verify_terminal=lambda x:json.loads(x)["requested_state"]=="INTERRUPTED")
    assert json.loads(term)["state"]=="INTERRUPTED" and json.loads(term)["observed"] is None
    second=rejected(lambda:invoke(children[0],None),"trial not reusable")
    payload,done,ran=invoke(children[1],head)
    assert ran and payload=={"peak_hz":440} and calls()==stages()==2
    nexthead=json.loads(done)["reservation_sha256"]
    third=rejected(lambda:invoke(children[2],nexthead),"arm aggregate budget")
    payload2,done2,ran2=invoke(children[1],head)
    assert not ran2 and (payload2,done2)==(payload,done) and calls()==2
    db.close()
    print("P09A_CRASH_CONTROL",json.dumps(dict(process_exit=73,initial_stage_committed=True,initial_terminal_missing=True,
        restart_no_redispatch=True,interruption_terminal=json.loads(term),subsequent_done=json.loads(done),
        total_actual_fft_calls=2,total_stage_rows=2,charged_reservations=2,third_attempt_rejected=True,
        exact_done_reuse=True,rejections=[first,second,third],scope="synthetic actual FFT and fixture authority; explicit conservative reconciliation; no production authority, hard deadline or actual crash-cost claim",acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="worker":worker(pathlib.Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory(prefix="p09a-crash-control-") as d:run(pathlib.Path(d))
