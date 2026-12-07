"""V01 targeted continuation freeze, not a grant or runtime dispatch.

G03 retains the exact old DONE prepare and old untouched mix child. G04–G06
use corrected fresh arms (only G04 prepare is a failed-stage reattempt).
Keep the prior ledger immutable during freeze and corrected batch; later
G03 continuation uses its original exact worker/recipe on the original arm.
"""
import json,pathlib,sys,tempfile
import sap
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import pipeline_v2_trial_failure as failure
import p09_native_mix as native
import p09_native_batch_control as batch
import v01_cpu_control as v
import unified
from knowledge_consumption import integrity
P=pathlib.Path
ROOT=P(__file__).resolve().parents[3]
OLD_HEAD="884e7f00618167bd7e1615dee5fd8ab4905d2510"
OLD_TREE="9772b127bee366af3b0c17fba1f3e7eb0b6905b3"
OLD_PLAN="784aa16535ee0773cb004a13766e785c973d3bfc1d2f71500f508dbdb5990b3f"
OLD_LEDGER="469f3b11b76d2040038c038cd84a4b7ceef6325aff135c3705b58926c8ec48c8"
DONE="cd5f86e43891e0dbd1daa766ae78fb518a9808c026c81bdb880bb722d284279f"
FAILED="b972c51c6544e66853b992f98c295aeebc388e4e6c188b9ea2e90eb023a64737"
def prior(w,z):
    root=w/"v01-cpu-batch-242-884e7f00";p=w/"v01-cpu-freeze-242-884e7f00/frozen-plan.private.json"
    c.need(sap.file_sha(p)==OLD_PLAN and sap.file_sha(root/"unified.sqlite")==OLD_LEDGER and sap.file_sha(root/"runtime-admission.json")=="ece31e37094b180e07e1dfa6297cded53fc63321393467713986d854f9e11972","V01 prior exact run")
    plan=sap.read_json(p);by={x["source_sha256"]:x for x in z["fresh"]};out=[]
    def read(h):
        raw=sap.safe(root,"objects/"+h).read_bytes();c.need(sap.digest(raw)==h,"V01 original object");return raw
    db=sap.ro(root/"unified.sqlite")
    try:
        c.need(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"V01 prior integrity")
        for a in plan["arms"]:
            x=by[a["source_sha256"]];n=x["ordinal"];path=P(x["input_locator"]);h=a["arm_sha256"];raw=read(h);arm=b._arm(raw,h,path,read,lambda r:r==raw)
            c.need(arm["children"]==[a["children"][k] for k in ("prepare","mix_cpu")],"V01 prior exact children")
            rows=db.execute("SELECT identity,sequence,receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(h,)).fetchall()
            expected={3:"DONE",4:"FAILED",5:"NOT_ATTEMPTED",6:"NOT_ATTEMPTED"}[n]
            item=dict(ordinal=n,source_sha256=a["source_sha256"],arm_sha256=h,children=a["children"],prepare=expected,mix="NOT_ATTEMPTED")
            if expected=="NOT_ATTEMPTED":
                c.need(not rows and b._stored(db,h,raw) is None,"V01 unattempted drift")
            else:
                c.need(len(rows)==1,"V01 prior attempt count")
                ident,seq,rh,rb,state,t=rows[0];res=json.loads(rb);term=json.loads(t)
                c.need(seq==1 and state==expected and sap.digest(t)==(DONE if n==3 else FAILED) and sap.digest(rb)==rh and term["reservation_sha256"]==rh==b._stored(db,h,raw) and res["child_sha256"]==a["children"]["prepare"],"V01 prior terminal")
                item.update(reservation_sha256=rh,terminal_sha256=sap.digest(t),reserved=res["reserved"],observed=term["observed"])
                if n==3:
                    payload,inp=integrity.read(db,a["source_sha256"],inv.NAME,ident,unified.identity);integrity.check_history(db,a["source_sha256"],inv.NAME,ident,payload,unified.identity)
                    c.need(json.loads(read(term["evidence_sha256"]))["payload_sha256"]==integrity.digest(payload),"V01 retained prepare payload")
                    _,pcm=native.restore(root/a["source_sha256"],path,arm["source"],payload,x["clock"],lambda s:s==arm["source"])
                    ch=json.loads(read(a["children"]["mix_cpu"]));recipe=json.loads(read(ch["recipe_sha256"]))
                    c.need(recipe["implementation_sha256"]==plan["implementation_sha256"] and recipe["assets"]==plan["assets"],"V01 old mix exact recipe")
                    item.update(prepare_payload_sha256=integrity.digest(payload),pcm_sha256=payload["shared"]["pcm_sha256"],pcm_bytes=pcm.nbytes,mix_budget=ch["budget"],mix_recipe_sha256=ch["recipe_sha256"],old_assets=recipe["assets"])
                    del pcm
                else:
                    ft,ev=failure.read_failed(db,h,ident,rh,sap.digest(t),read_blob=read,verify_terminal=lambda q:q==t)
                    c.need(ev["process"]["per_file_limit"]==64*1024**2,"V01 prior failure limit")
                    item["failure_evidence_sha256"]=term["evidence_sha256"]
            out.append(item)
        c.need(len(out)==4 and [x["ordinal"] for x in out]==[3,4,5,6],"V01 prior order")
    finally:db.close()
    c.need(sap.file_sha(root/"unified.sqlite")==OLD_LEDGER,"V01 prior read only")
    return out

def corrected_rows(w,head,z,history):
    rows=v.rows(w,head,z)[1:];by={x["ordinal"]:x for x in history}
    for r in rows:
        n=r["authority"]["ordinal"]
        r["authority"].update(prior_plan_sha256=OLD_PLAN,prior_ledger_sha256=OLD_LEDGER,prior_arm_sha256=by[n]["arm_sha256"],prior_prepare=by[n]["prepare"],prior_terminal_sha256=by[n].get("terminal_sha256"),scope="V01_CORRECTED_CPU_CONTINUATION_ONLY")
    return rows

def freeze(w,head,evdir,dest):
    z=v.load(w);hist=prior(w,z);rows=corrected_rows(w,head,z,hist)
    assets={str(P(f).relative_to(ROOT)):c.file_sha(P(f)) for f in (P(__file__),P(v.__file__),P(v.fixed.__file__),ROOT/"pipelines/music-analysis/song_assets/pipeline_v2_local_process.py")}
    for r in rows:
        for stage in ("prepare","mix_cpu"):
            native.file_limit(stage,r["clock"],r["costs"][stage])
    sub=dest/"corrected";sub.mkdir(mode=0o700)
    new=batch.run_batch(w,head,evdir,sub,rows,authorize=lambda x:x in rows and c.file_sha(x["path"])==x["source"]["content_sha256"],arm_ref="V01-corrected-three-cpu-v1",result_scope="THREE_V01_CORRECTED_CPU_ONLY",slots=1,output_capacity=z["capacity"]["output_bytes"],freeze_only=True,extra_assets=assets)
    prior_reserved={k:sum(x.get("reserved",{}).get(k,0) for x in hist) for k in b.KEYS}
    fresh_reserved={k:sum(r["costs"][s][k] for r in rows for s in ("prepare","mix_cpu"))+hist[0]["mix_budget"][k] for k in b.KEYS}
    return dict(format="audio-kg-v01-targeted-continuation/1",candidate_sha256=v.CANDIDATE,old_head=OLD_HEAD,old_tree=OLD_TREE,old_plan_sha256=OLD_PLAN,old_ledger_sha256=OLD_LEDGER,head=head,history=hist,corrected_plan=new,old_mix=dict(ordinal=3,arm_sha256=hist[0]["arm_sha256"],child_sha256=hist[0]["children"]["mix_cpu"],recipe_sha256=hist[0]["mix_recipe_sha256"],expected_head=hist[0]["reservation_sha256"],worker_head=OLD_HEAD),prior_reserved=prior_reserved,new_reserved=fresh_reserved,lifetime_reserved={k:prior_reserved[k]+fresh_reserved[k] for k in b.KEYS},new_attempts=7,failed_stage_reattempts=1,execution_order=["corrected_G04_G05_G06_prepare_then_mix","original_exact_G03_mix_only"],dispatch="NOT_ADMITTED",acceptedClaims=0)
def admission(raw,plan,verify):
    expected=dict(format="audio-kg-v01-continuation-admission/1",plan_sha256=sap.digest(sap.canonical(plan)),head=plan["head"],old_head=OLD_HEAD,old_ledger_sha256=OLD_LEDGER,decision="ADMIT_SEVEN_TARGETED_CPU_STAGES",new_attempts=7,failed_stage_reattempts=1,gpu_calls=0,provider_calls=0,asr_calls=0)
    c.need(callable(verify) and raw==sap.canonical(expected) and verify(raw) is True,"V01 continuation current authority")
    return expected["plan_sha256"]
if __name__=="__main__":
    w=P(sys.argv[1]);head=sys.argv[2];ev=P(sys.argv[3]);dest=P(sys.argv[4])
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"V01 fresh continuation freeze")
    dest.mkdir(mode=0o700);plan=freeze(w,head,ev,dest);raw=sap.canonical(plan);f=dest/"continuation-plan.private.json";f.write_bytes(raw);f.chmod(0o600)
    with tempfile.TemporaryDirectory(dir=w,prefix=".v01-continuation-") as td:
        c.need(freeze(w,head,ev,P(td))==plan,"V01 continuation repeat")
    c.need(not (dest/"corrected/unified.sqlite").exists(),"V01 continuation freeze no dispatch")
    try:admission(b"{}",plan,lambda _:False)
    except ValueError:pass
    else:raise AssertionError("missing authority")
    print("V01_CONTINUATION",json.dumps(dict(plan_sha256=sap.digest(raw),head=head,old_head=OLD_HEAD,old_ledger_sha256=OLD_LEDGER,prior_reserved=plan["prior_reserved"],new_reserved=plan["new_reserved"],lifetime_reserved=plan["lifetime_reserved"],new_attempts=7,failed_stage_reattempts=1,corrected_arms=len(plan["corrected_plan"]["arms"]),retained_prepare_bytes=plan["history"][0]["pcm_bytes"],dispatch=plan["dispatch"],acceptedClaims=0),sort_keys=True),flush=True)
