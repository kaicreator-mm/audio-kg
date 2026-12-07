"""V01 corrected phase; the caller authenticates current admission and owns the batch lock."""
import pathlib,tempfile,os,json
import sap
import sap_v2_contract as c
import v01_continuation as cont
import v01_cpu_control as v
import p09_native_batch_control as batch
P=pathlib.Path
ROOT=P(__file__).resolve().parents[3]
PLAN_HEAD="7c1e238f00f4e597717df835d656e4d844206bb2"
PLAN_SHA="8f01c128709fabb7ae0cf85803041cf741f628a09fbe54ae10f2e3d5c010a9c0"
def load(w):
    f=w/"v01-continuation-freeze-242-7c1e238f/continuation-plan.private.json"
    c.need(sap.file_sha(f)==PLAN_SHA,"V01 continuation plan pin")
    p=sap.read_json(f)
    c.need(p["head"]==PLAN_HEAD and p["old_ledger_sha256"]==cont.OLD_LEDGER and p["new_attempts"]==7,"V01 continuation scope")
    return p
def actual_assets():
    return {name:sap.file_sha(P(__file__).parent/name) for name in ("v01_corrected_execution.py","v01_historical_mix.py","v01_continuation_gate.py")}
def admit(raw,plan,controller_head,controller_assets,verify):
    c.need(controller_assets==actual_assets(),"V01 continuation controller bytes")
    expected=dict(format="audio-kg-v01-continuation-execution/1",plan_sha256=sap.digest(sap.canonical(plan)),plan_head=plan["head"],controller_head=controller_head,controller_assets=controller_assets,old_head=plan["old_head"],old_ledger_sha256=plan["old_ledger_sha256"],decision="ADMIT_SEVEN_TARGETED_CPU_STAGES",new_attempts=7,failed_stage_reattempts=1,gpu_calls=0,provider_calls=0,asr_calls=0)
    c.need(raw==sap.canonical(expected) and callable(verify) and verify(raw) is True,"V01 current continuation authority")
    return expected
def write_private(p,raw):
    with p.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    p.chmod(0o600)
def preflight(w,evdir,plan):
    z=v.load(w);hist=cont.prior(w,z)
    with tempfile.TemporaryDirectory(dir=w,prefix=".v01-cont-") as td:
        c.need(cont.freeze(w,plan["head"],evdir,P(td))==plan,"V01 continuation frozen drift")
    return z,hist
def execute(w,evdir,root,controller_head,controller_assets,raw,verify):
    plan=load(w);admit(raw,plan,controller_head,controller_assets,verify)
    c.need(root.parent.resolve()==w.resolve() and not root.exists(),"V01 corrected fresh root")
    z,hist=preflight(w,evdir,plan);rows=cont.corrected_rows(w,plan["head"],z,hist)
    assets={str(P(f).relative_to(ROOT)):c.file_sha(P(f)) for f in (P(cont.__file__),P(v.__file__),P(v.fixed.__file__),ROOT/"pipelines/music-analysis/song_assets/pipeline_v2_local_process.py")}
    root.mkdir(mode=0o700);write_private(root/"runtime-admission.json",raw)
    result=batch.run_batch(w,plan["head"],evdir,root,rows,authorize=lambda x:x in rows and verify(raw) is True and c.file_sha(x["path"])==x["source"]["content_sha256"],arm_ref="V01-corrected-three-cpu-v1",result_scope="THREE_V01_CORRECTED_CPU_ONLY",slots=1,output_capacity=z["capacity"]["output_bytes"],extra_assets=assets)
    c.need(result["actual_calls"]==result["cache_reopen_hits"]==6 and sap.file_sha(w/"v01-cpu-batch-242-884e7f00/unified.sqlite")==cont.OLD_LEDGER,"V01 corrected completion")
    return result
