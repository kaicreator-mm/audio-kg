"""Continue an exact untouched native mix child in its original arm.
Use the historical implementation overlay, never migrate a DONE row.
Caller holds the source-local lock and authenticates execution scope.
"""
import pathlib,json
import sap,unified
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import p09_native_mix as native
import p09_native_delivery as delivery
import p09_stage_major_admission as sched
from knowledge_consumption import integrity
P=pathlib.Path
ROOT=P(native.__file__).resolve().parents[3]
def context(root,path,a,plan,ledger_pin,prepare_pin):
    c.need(sap.file_sha(root/"unified.sqlite")==ledger_pin,"V01 old ledger pin")
    def read(h):
        raw=sap.safe(root,"objects/"+h).read_bytes();c.need(sap.digest(raw)==h,"V01 old object pin");return raw
    anchor=a["arm_sha256"];ar=read(anchor);arm=b._arm(ar,anchor,path,read,lambda x:x==ar)
    c.need(arm["children"]==[a["children"][k] for k in ("prepare","mix_cpu")],"V01 old child scope")
    child=read(a["children"]["mix_cpu"]);ch=json.loads(child);recipe=json.loads(read(ch["recipe_sha256"]))
    scope=recipe["scope"];impl=plan["implementation_sha256"];evidence=[plan[k] for k in ("binding_sha256","r04_index_sha256","matched_receipt_sha256")];binding=read(evidence[0])
    c.need(recipe["assets"]==plan["assets"] and recipe["implementation_sha256"]==impl and sap.digest(native.WORKER.read_bytes())==impl,"V01 old implementation")
    native.check_recipe(ch,scope,impl,evidence,binding,read)
    db=sap.ro(root/"unified.sqlite")
    try:
        rows=db.execute("SELECT identity,receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(anchor,)).fetchall()
        c.need(len(rows)==1,"V01 old mix already attempted")
        ident,rh,body,state,t=rows[0];r=json.loads(body);term=json.loads(t)
        c.need(state=="DONE" and sap.digest(t)==prepare_pin and sap.digest(body)==rh and b._stored(db,anchor,ar)==rh and term["reservation_sha256"]==rh and r["child_sha256"]==a["children"]["prepare"],"V01 old prepare identity")
        source=arm["source"];payload,inp=integrity.read(db,source["content_sha256"],inv.NAME,ident,unified.identity);integrity.check_history(db,source["content_sha256"],inv.NAME,ident,payload,unified.identity)
        ev=json.loads(read(term["evidence_sha256"]));c.need(ev["payload_sha256"]==integrity.digest(payload) and ev["observed"]==term["observed"],"V01 old prepare payload")
        pcmroot=root/source["content_sha256"];_,pcm=native.restore(pcmroot,path,source,payload,scope["clock"],lambda s:s==source)
        c.need(pcm.nbytes==scope["clock"]["frame_count"]*scope["clock"]["source_channels"]*4,"V01 old PCM geometry");del pcm
    finally:db.close()
    c.need(sap.file_sha(root/"unified.sqlite")==ledger_pin,"V01 old read only")
    return dict(arm=ar,anchor=anchor,source=source,child=child,ch=ch,scope=scope,impl=impl,evidence=evidence,binding=binding,prior=payload,prior_terminal=t,prior_identity=ident,prior_input=inp,expected_head=rh,assets=recipe["assets"],read=read,path=path,pcmroot=pcmroot)

def execute(root,path,a,plan,ledger_pin,prepare_pin,target,head,authorize):
    c.need(callable(authorize) and authorize() is True and not target.exists(),"V01 old mix current authority")
    st=context(root,path,a,plan,ledger_pin,prepare_pin);read=st["read"];source=st["source"];arm=st["arm"];anchor=st["anchor"];child=st["child"]
    def put(raw):
        h=sap.digest(raw);p=root/"objects"/h
        if p.exists():c.need(p.read_bytes()==raw,"V01 old immutable object")
        else:
            with p.open("xb") as f:f.write(raw)
        return h
    db=unified.open_db(root/"unified.sqlite");observations=[]
    def auth(s):return s==source and authorize() is True and c.file_sha(path)==s["content_sha256"]
    args=dict(read_blob=read,admit_arm=lambda r:r==arm and auth(source),admit_child=lambda r:r==child)
    try:
        pr=dict(prepare_payload=put(c.canonical(st["prior"])),prepare_terminal=put(st["prior_terminal"]))
        inp=inv.inputs(arm,anchor,child,sap.digest(child),path,st["scope"],st["impl"],st["evidence"],pr,**args);identity=unified.identity(inv.NAME,inp)
        entry=dict(arm=arm,anchor=anchor,path=path,child=child,**args)
        def call(expected,terminal=None):
            return native.invoke(db,st["pcmroot"],path,arm,anchor,child,sap.digest(child),st["scope"],st["impl"],st["evidence"],st["prior"],pr,expected,**args,put=put,admit_attempt=lambda r:authorize() is True and json.loads(r)["identity_sha256"]==identity,verify_inputs=lambda r:r==c.canonical(inp),verify_terminal=lambda r:authorize() is True and (terminal is None or r==terminal),authorize_source=auth,binding=st["binding"],observe=observations.append)
        saved={}
        def dispatch(e,row):
            c.need(row["expected_head"]==st["expected_head"],"V01 old mix head")
            z,t,ran=call(row["expected_head"]);c.need(ran,"V01 old mix fresh only");saved.update(payload=z,terminal=t);return t
        report=sched.run_native_phase(db,[entry],"mix_cpu",slots=dict(cpu=1,gpu=0,provider=0),capacity={k:st["ch"]["budget"][k] for k in ("host_bytes","gpu_bytes","output_bytes")},max_batch=1,invoke_child=dispatch)
        c.need(len(report["completed"])==1 and len(observations)==1,"V01 old mix actual")
        db.close();db=unified.open_db(root/"unified.sqlite")
        z,t,ran=call(None,saved["terminal"]);c.need(not ran and z==saved["payload"] and t==saved["terminal"] and len(observations)==1,"V01 old mix cache reopen")
        def verify_attempt(stage,payload,terminal):
            i,expected,pp,tt=(st["prior_identity"],st["prior_input"],st["prior"],st["prior_terminal"]) if stage=="prepare" else (identity,inp,z,t)
            actual,ai=integrity.read(db,source["content_sha256"],inv.NAME,i,unified.identity);integrity.check_history(db,source["content_sha256"],inv.NAME,i,actual,unified.identity)
            return auth(source) and actual==payload==pp and ai==expected and terminal==tt and db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,i)).fetchone()==("DONE",tt)
        target.mkdir(mode=0o700)
        receipt=delivery.deliver(target,st["pcmroot"],path,source,st["prior"],z,st["prior_terminal"],t,ROOT/"docs/architecture/v020/song-assets",head,st["assets"],authorize_source=auth,verify_attempt=verify_attempt)
        out=dict(format="audio-kg-v01-old-mix-result/1",source_sha256=source["content_sha256"],arm_sha256=anchor,prepare_terminal_sha256=prepare_pin,mix_terminal_sha256=sap.digest(t),actual_calls=1,cache_reopen_hits=1,observed=json.loads(t)["observed"],seal=receipt["seal"],knowledge_queries=receipt["knowledge_queries"],render=receipt["render"],acceptedClaims=0)
        (target/"continuation-result.json").write_bytes(sap.canonical(out))
        return out
    finally:db.close()
