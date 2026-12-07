"""Continuation controls. Only constructed audio is ever dispatched here."""
import pathlib,tempfile,sys,json,wave,os
import numpy as np
import sap,unified
import sap_v2_contract as c
import pipeline_v2_intent as intent
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import p09_native_mix as native
import p09_native_batch_control as batch
import v01_corrected_execution as gate
import v01_continuation_gate as cross
import v01_historical_mix as old
P=pathlib.Path
def refuse(fn,why):
    try:fn()
    except ValueError as e:assert why in str(e),(why,str(e))
    else:raise AssertionError("expected refusal "+why)
def fixture(root,i):
    path=root/("tone-"+str(i)+".wav");rate=44100;n=20*rate;t=np.arange(n)/rate
    mono=(.23*np.sin(2*np.pi*(220+55*i)*t)+.13*np.sin(2*np.pi*(330+55*i)*t))*(.3+.7*(np.mod(t,.5)<.12))
    x=np.stack([mono,mono*.9],axis=1)
    with wave.open(str(path),"wb") as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(rate);f.writeframes((x*32767).astype("<i2").tobytes())
    source=intent.source_identity(path,sap.file_sha(path),"fixture-"+str(i),{})
    clock=dict(sample_rate_hz=rate,frame_count=n,source_channels=2)
    costs={s:dict(wall_seconds=60,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=32*1024**2,provider_calls=0) for s in ("prepare","mix_cpu")}
    return dict(path=path,source=source,clock=clock,costs=costs,authority=dict(format="constructed-v01-test",source=source,acceptedClaims=0))
def runargs(w,head,ev,r,rows,freeze):
    return batch.run_batch(w,head,ev,r,rows,authorize=lambda x:x in rows and x["authority"]["format"]=="constructed-v01-test",arm_ref="V01-constructed-control",result_scope="THREE_V01_CORRECTED_CPU_ONLY",slots=1,output_capacity=32*1024**2,freeze_only=freeze)
def authority_control():
    p=dict(head="1"*40,old_head="2"*40,old_ledger_sha256="3"*64)
    h="4"*40;assets=gate.actual_assets()
    z=dict(format="audio-kg-v01-continuation-execution/1",plan_sha256=sap.digest(sap.canonical(p)),plan_head=p["head"],controller_head=h,controller_assets=assets,old_head=p["old_head"],old_ledger_sha256=p["old_ledger_sha256"],decision="ADMIT_SEVEN_TARGETED_CPU_STAGES",new_attempts=7,failed_stage_reattempts=1,gpu_calls=0,provider_calls=0,asr_calls=0)
    raw=sap.canonical(z);assert gate.admit(raw,p,h,assets,lambda q:q==raw)==z
    refuse(lambda:gate.admit(raw,p,h,assets,lambda _:False),"current continuation authority")
    refuse(lambda:gate.admit(raw,p,"5"*40,assets,lambda _:True),"current continuation authority")
    refuse(lambda:gate.admit(raw,p,h,{},lambda _:True),"controller bytes")
def corrected(w,head,ev):
    authority_control()
    p=gate.load(w);z,hist=gate.preflight(w,ev,p);assert len(hist)==4 and hist[0]["prepare"]=="DONE"
    with tempfile.TemporaryDirectory(prefix="v01-corrected-control-",dir=w) as d:
        r=P(d);rows=[fixture(r,i) for i in range(3)];f=r/"frozen";f.mkdir();plan=runargs(w,head,ev,f,rows,True)
        out=r/"actual";out.mkdir();raw=b"constructed-admission";(out/"runtime-admission.json").write_bytes(raw)
        result=runargs(w,head,ev,out,rows,False)
        assert result["actual_calls"]==result["cache_reopen_hits"]==6
        pin=cross.corrected_readback(out,dict(corrected_plan=plan),raw)
        refuse(lambda:cross.corrected_readback(out,dict(corrected_plan=plan),b"wrong"),"admission drift")
        db=unified.open_db(out/"unified.sqlite");db.execute("UPDATE sap_v2_trial_reservation SET state='FAILED' WHERE sequence=2");db.commit();db.close()
        refuse(lambda:cross.corrected_readback(out,dict(corrected_plan=plan),raw),"corrected ledger")
        print("CORRECTED_CONTROL",json.dumps(dict(actual_constructed_calls=6,cache_hits=6,songs=3,query_count=sum(x["knowledge_queries"] for x in result["rows"]),receipt_pin=pin,real_preflight="PASS",negative_controls=5,controller_assets=gate.actual_assets()),sort_keys=True),flush=True)
def historical(w,head,ev):
    p=gate.load(w);z=gate.v.load(w);a=sap.read_json(w/"v01-cpu-freeze-242-884e7f00/frozen-plan.private.json")
    hist=old.context(w/"v01-cpu-batch-242-884e7f00",P(z["fresh"][0]["input_locator"]),a["arms"][0],a,p["old_ledger_sha256"],p["history"][0]["terminal_sha256"])
    assert hist["expected_head"]==p["old_mix"]["expected_head"]
    del hist
    with tempfile.TemporaryDirectory(prefix="v01-old-control-",dir=w) as d:
        r=P(d);row=fixture(r,8);root=r/"original";root.mkdir()
        plan=runargs(w,head,ev,root,[row],True);a=plan["arms"][0];anchor=a["arm_sha256"];source=row["source"];path=row["path"]
        def read(h):
            p=root/"objects"/h;return p.read_bytes() if p.is_file() else None
        def put(raw):
            h=sap.digest(raw);p=root/"objects"/h
            if p.exists():assert p.read_bytes()==raw
            else:p.write_bytes(raw)
            return h
        arm=read(anchor);ch=read(a["children"]["prepare"]);recipe=json.loads(read(json.loads(ch)["recipe_sha256"]))
        evidence=[plan[k] for k in ("binding_sha256","r04_index_sha256","matched_receipt_sha256")]
        args=dict(read_blob=read,admit_arm=lambda q:q==arm,admit_child=lambda q:q==ch)
        db=unified.open_db(root/"unified.sqlite");b.initialize(db);b.open_arm(db,arm,anchor,path,read_blob=read,admit_arm=args["admit_arm"])
        observed=[]
        payload,t,ran=native.invoke(db,root/source["content_sha256"],path,arm,anchor,ch,sap.digest(ch),recipe["scope"],plan["implementation_sha256"],evidence,None,{},None,**args,put=put,admit_attempt=lambda _:True,verify_inputs=lambda _:True,verify_terminal=lambda _:True,authorize_source=lambda s:s==source,binding=read(evidence[0]),observe=observed.append)
        assert ran and len(observed)==1;db.close()
        ledger=sap.file_sha(root/"unified.sqlite");pin=sap.digest(t);target=r/"delivery"
        refuse(lambda:old.execute(root,path,a,plan,ledger,pin,target,head,lambda:False),"current authority")
        refuse(lambda:old.context(root,path,a,plan,"0"*64,pin),"ledger pin")
        assert sap.file_sha(root/"unified.sqlite")==ledger
        result=old.execute(root,path,a,plan,ledger,pin,target,head,lambda:True)
        assert result["actual_calls"]==result["cache_reopen_hits"]==1
        db=sap.ro(root/"unified.sqlite");rows=db.execute("SELECT state,terminal FROM sap_v2_trial_reservation ORDER BY sequence").fetchall();assert len(rows)==2 and rows[0]==("DONE",t) and rows[1][0]=="DONE";db.close()
        refuse(lambda:old.context(root,path,a,plan,sap.file_sha(root/"unified.sqlite"),pin),"already attempted")
        print("HISTORICAL_CONTROL",json.dumps(dict(real_old_context="PASS",constructed_prepare=1,constructed_mix=1,cache_hits=1,prepare_terminal_unchanged=True,query_count=result["knowledge_queries"],negative_controls=3,controller_assets=gate.actual_assets()),sort_keys=True),flush=True)
if __name__=="__main__":
    mode,w,head,ev=sys.argv[1:];{"corrected":corrected,"historical":historical}[mode](P(w),head,P(ev))
