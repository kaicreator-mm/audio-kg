"""V01 first CPU scope freeze and authenticated dispatch adapter.

Freeze uses only current verified private input membership. Actual execution
requires a separately authenticated Owner admission of the exact frozen plan;
caller must authenticate the GitHub comment live, not construct a grant.
"""
import pathlib,sys,json,tempfile,os
import sap
import sap_v2_contract as c
import pipeline_v2_intent as intent
import p09_native_batch_control as batch
import v01_fixed_cohort as fixed
P=pathlib.Path
CANDIDATE="148d49935e1d143522543a184b2e045b001b253fa2e74b4f5617e45ec72560de"
def load(w):
    p=w/"v01-fixed-cohort-242-18708a13/cpu-candidate.private.json"
    raw=p.read_bytes();c.need(sap.digest(raw)==CANDIDATE and sap.canonical(fixed.scope(w))==raw,"V01 exact candidate")
    return json.loads(raw)
def rows(w,head,z):
    out=[]
    for x in z["fresh"]:
        path=P(x["input_locator"]);s=intent.source_identity(path,x["source_sha256"],"v01-"+str(x["ordinal"]),{})
        c.need(s["bytes"]==x["source_bytes"],"V01 exact bytes")
        out.append(dict(path=path,source=s,clock=x["clock"],costs=x["stage_budgets"],authority=dict(format="audio-kg-v01-cpu-scope/1",candidate_sha256=CANDIDATE,head=head,claim_comment=7477187909,source=s,ordinal=x["ordinal"],scope="LOCAL_CPU_TECHNICAL_ONLY",acceptedClaims=0)))
    return out
def freeze(w,head,evdir,root):
    z=load(w);r=rows(w,head,z)
    return batch.run_batch(w,head,evdir,root,r,authorize=lambda x:x in r and c.file_sha(x["path"])==x["source"]["content_sha256"],arm_ref="V01-four-fresh-cpu-v1",result_scope="FOUR_FIXED_V01_CPU_ONLY",slots=1,output_capacity=z["capacity"]["output_bytes"],freeze_only=True,extra_assets={"tools/music-analysis/research/v01_cpu_control.py":c.file_sha(P(__file__)),"tools/music-analysis/research/v01_fixed_cohort.py":c.file_sha(P(fixed.__file__))})
def admission(raw,plan,head,verify):
    h=sap.digest(sap.canonical(plan));expected=dict(format="audio-kg-v01-cpu-admission/1",candidate_sha256=CANDIDATE,plan_sha256=h,head=head,claim_comment=7477187909,decision="ADMIT_ONE_CPU_BATCH",ordinals=[3,4,5,6],max_attempts_per_stage=1,gpu_calls=0,provider_calls=0,asr_calls=0)
    c.need(raw==sap.canonical(expected) and callable(verify) and verify(raw) is True,"V01 current exact runtime authority")
    return h
def execute(w,head,evdir,root,plan,raw,verify):
    c.need(not root.exists() and root.parent.resolve()==w.resolve(),"V01 fresh run root")
    z=load(w);r=rows(w,head,z)
    with tempfile.TemporaryDirectory(dir=w,prefix=".v01-freeze-") as td:
        actual=freeze(w,head,evdir,P(td))
    c.need(plan==actual,"V01 frozen plan drift")
    admission(raw,plan,head,verify)
    root.mkdir(mode=0o700)
    # Keep the actual admission in private source-local run evidence.
    f=root/"runtime-admission.json";f.write_bytes(raw);f.chmod(0o600)
    return batch.run_batch(w,head,evdir,root,r,authorize=lambda x:x in r and verify(raw) is True and c.file_sha(x["path"])==x["source"]["content_sha256"],arm_ref="V01-four-fresh-cpu-v1",result_scope="FOUR_FIXED_V01_CPU_ONLY",slots=1,output_capacity=z["capacity"]["output_bytes"],extra_assets={"tools/music-analysis/research/v01_cpu_control.py":c.file_sha(P(__file__)),"tools/music-analysis/research/v01_fixed_cohort.py":c.file_sha(P(fixed.__file__))})
if __name__=="__main__":
    w=P(sys.argv[1]);head=sys.argv[2];ev=P(sys.argv[3]);dest=P(sys.argv[4])
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"V01 fresh freeze root")
    dest.mkdir(mode=0o700);plan=freeze(w,head,ev,dest)
    raw=sap.canonical(plan);f=dest/"frozen-plan.private.json";f.write_bytes(raw);f.chmod(0o600)
    c.need(not (dest/"unified.sqlite").exists(),"V01 freeze must not dispatch")
    with tempfile.TemporaryDirectory(dir=w,prefix=".v01-freeze-") as td:
        c.need(freeze(w,head,ev,P(td))==plan,"V01 exact repeat freeze")
    try:admission(b"{}",plan,head,lambda _:False)
    except ValueError:pass
    else:raise AssertionError("missing admission accepted")
    print("V01_FROZEN",json.dumps(dict(plan_sha256=sap.digest(raw),arms=len(plan["arms"]),children=sum(len(x["children"]) for x in plan["arms"]),head=head,binding=plan["binding_sha256"],matched=plan["matched_receipt_sha256"],dispatch="NOT_ADMITTED",ledger_created=False,acceptedClaims=0),sort_keys=True),flush=True)
