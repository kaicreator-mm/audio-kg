"""P09 native local mix stages using existing P09A bounded invocation.

Limited local adaptation only. Exact source, P04 binding, R04 scope and
current authority are supplied by the controller. No ASR/provider/GPU.
"""
import base64,io,json,os,pathlib,sys
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_prepare as prep
import pipeline_v2_pcm as pcm
import pipeline_v2_mix_features as mix
import pipeline_v2_normalization_quality as quality
import pipeline_v2_trial_budget as budget
import pipeline_v2_trial_invoke as trial
import pipeline_v2_trial_failure as failure
from song_assets.pipeline_v2_local_process import Limits,run_json,MAX_FILE_BYTES
from music_algorithms.acoustic_frames import measure
from knowledge_consumption import integrity
import unified
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3]
WORKER=P(__file__).resolve()
sha=budget.sha

def restore(root,path,source,z,clock,authorize):
    c.need(z["format"]=="audio-kg-p09-native-prepare/1" and z["acceptedClaims"]==0,"P09 prepare payload")
    raw=c.canonical(z["prepared"]);receipt=c.canonical(z["shared"])
    x=pcm.restore(root,receipt,sha(receipt),raw,sha(raw),source,path,authorize=authorize)
    c.need(z["prepared"]["clock"]==clock,"P09 actual native clock")
    return raw,x

def worker(stage,path,root,source,scope,prior,binding):
    auth=lambda s:s==source
    if stage=="prepare":
        raw,x=prep.prepare(path,source,duration="long-360",authorize=auth)
        c.need(json.loads(raw)["clock"]==scope["clock"],"P09 expected clock")
        receipt=pcm.persist(root,raw,x,sha(raw),source)
        result=dict(format="audio-kg-p09-native-prepare/1",prepared=json.loads(raw),shared=json.loads(receipt),acceptedClaims=0)
    elif stage=="mix_cpu":
        raw,x=restore(root,path,source,prior,scope["clock"],auth)
        rr,y=pcm.resample(root,raw,x,sha(raw),source,22050,authorize=auth)
        lo,hi=scope["start_frame"],scope["end_frame"]
        observed=json.loads(mix.analyze(root,path,raw,sha(raw),rr,sha(rr),source,lo,hi,binding,sha(binding),
            authorize_source=auth,authorize_adaptation=lambda b,s,a,z:b==binding and s==source and (a,z)==(lo,hi),allowed_route="FIXED_CQT_CANDIDATE"))
        # Only previously limited fixed route (or explicit cancellation) is
        # consumable in this slice; never promote adaptive candidate output.
        c.need(observed["route"] in (None,"FIXED_CQT_CANDIDATE"),"P09 route outside limited qualification")
        arrays=measure(x[lo:hi],scope["clock"]["sample_rate_hz"])
        arrays["start_frame"]+=lo;arrays["end_frame"]+=lo
        out=io.BytesIO();np.savez_compressed(out,**arrays);asset=out.getvalue()
        result=dict(format="audio-kg-p09-native-mix/1",source_sha256=source["content_sha256"],
            prepared_sha256=sha(raw),resampled=json.loads(rr),observation=observed,
            acoustic_base64=base64.b64encode(asset).decode("ascii"),acoustic_sha256=sha(asset),acceptedClaims=0)
    else:raise ValueError("P09 fixed worker stage")
    print(json.dumps(result,allow_nan=False,separators=(",",":")),flush=True)

def validate(stage,root,path,source,scope,z,prior,binding,authorize):
    if stage=="prepare":
        restore(root,path,source,z,scope["clock"],authorize);return True
    c.need(stage=="mix_cpu" and z["format"]=="audio-kg-p09-native-mix/1" and z["acceptedClaims"]==0 and z["source_sha256"]==source["content_sha256"],"P09 mix identity")
    raw,x=restore(root,path,source,prior,scope["clock"],authorize)
    lo,hi=scope["start_frame"],scope["end_frame"]
    rr=c.canonical(z["resampled"])
    pcm.region(root,rr,sha(rr),raw,sha(raw),source,path,lo,hi,authorize=authorize)
    o=z["observation"]
    c.need(z["prepared_sha256"]==sha(raw) and o["source_sha256"]==source["content_sha256"] and o["prepared_sha256"]==sha(raw)
        and o["resampled_sha256"]==sha(rr) and o["binding_sha256"]==sha(binding) and o["clock"]==scope["clock"] and o["interval"]==[lo,hi]
        and o["acceptedClaims"]==0 and o["route"] in (None,"FIXED_CQT_CANDIDATE"),"P09 mix binding")
    if o["status"]=="OBSERVED":
        c.need(o["route"]=="FIXED_CQT_CANDIDATE" and o["chord_truth"]==o["beat_truth"]=="NOT_ASSESSED" and o["chords"]
            and o["chords"][0]["start_frame"]==lo and o["chords"][-1]["end_frame"]==hi
            and all(a["end_frame"]==b["start_frame"] for a,b in zip(o["chords"],o["chords"][1:]))
            and all(lo<=a<hi for a in o["beats"]),"P09 candidate coverage")
    else:c.need(o["status"]=="PARTIAL" and o["reason"]=="MONO_CANCELLATION" and not o["beats"] and not o["chords"],"P09 abstention")
    asset=base64.b64decode(z["acoustic_base64"],validate=True)
    c.need(sha(asset)==z["acoustic_sha256"],"P09 acoustic pin")
    quality.numeric("acoustic",asset,[lo,hi],scope["clock"])
    return True

def check_recipe(obj,scope,impl,evidence,binding,read_blob):
    raw=read_blob(obj["recipe_sha256"])
    c.need(isinstance(raw,bytes) and sha(raw)==obj["recipe_sha256"],"P09 recipe pin")
    z=json.loads(raw);stage=obj["stage"]
    c.need(c.canonical(z)==raw and z["format"]=="audio-kg-p09-native-recipe/1" and z["stage"]==stage
        and z["source"]==obj["source"] and z["scope"]==scope and z["implementation_sha256"]==impl and z["acceptedClaims"]==0
        and z["binding_sha256"]==sha(binding) and z["route"]==("NATIVE_DECODE" if stage=="prepare" else "FIXED_CQT_CANDIDATE"),"P09 recipe scope")
    c.need(set(evidence)=={z[k] for k in ("binding_sha256","r04_index_sha256","r04_matched_receipt_sha256")},"P09 evidence selection")
    c.need(z["assets"] and all((ROOT/p).resolve().is_relative_to(ROOT) and c.file_sha(ROOT/p)==h for p,h in z["assets"].items()),"P09 recipe implementation assets")
    for h in evidence:
        v=read_blob(h);c.need(isinstance(v,bytes) and sha(v)==h,"P09 recipe evidence pin")
    index=json.loads(read_blob(z["r04_index_sha256"]));combo=index["records"]["COMBO-R04-MATCHED@1"]
    c.need(combo["state"]=="LIMITED" and combo["scope"]=="RETAINED_LOCAL" and z["r04_matched_receipt_sha256"]=="0ebf0f04afbdecf02c4ba1aea171efca7ca756d1f5311904bb0a5462f0cf32bd","P09 limited matched route")
    return z

def scratch_inventory(root):
    root=P(root);c.need(root.is_dir() and not root.is_symlink(),"P09 private PCM root")
    result={}
    for p in root.iterdir():
        c.need(p.is_file() and not p.is_symlink() and (p.name.endswith(".f32le") or p.name.startswith(".pcm-")),"P09 unexpected PCM scratch")
        result[p.name]=(p.stat().st_size,c.file_sha(p))
    return result

def retained_bytes(before,after):
    c.need(all(after.get(k)==v for k,v in before.items()),"P09 prior PCM changed")
    return sum(v[0] for k,v in after.items() if k not in before)

def file_limit(stage,clock,cost):
    """Per-file enforcement must fit the full retained PCM and stage budget."""
    c.need(stage in ("prepare","mix_cpu"),"P09 native file stage")
    c.clock_check(clock)
    frames=clock["frame_count"];channels=clock["source_channels"]
    if stage=="mix_cpu":frames=sap.mapped(frames,clock["sample_rate_hz"],22050)
    required=frames*channels*4
    cap=min(cost["output_bytes"],max(64*1024**2,required),MAX_FILE_BYTES)
    c.need(cap>=max(4096,required),"P09 PCM file limit exceeds bounded output budget")
    return cap

def invoke(db,root,path,arm,anchor,child,ch,scope,impl,evidence,prior,prerequisites,head,*,read_blob,put,admit_arm,admit_child,admit_attempt,verify_inputs,verify_terminal,authorize_source,binding,observe):
    obj=json.loads(child);source=obj["source"];stage=obj["stage"];cost=obj["budget"]
    c.need(stage in ("prepare","mix_cpu") and cost["gpu_bytes"]==cost["provider_calls"]==0 and sha(WORKER.read_bytes())==impl,"P09 fixed native CPU worker")
    c.need(callable(authorize_source) and authorize_source(source) is True,"P09 source authority")
    c.need((stage=="prepare" and prior is None and not prerequisites) or
           (stage=="mix_cpu" and prior is not None and prerequisites.get("prepare_payload")==sha(c.canonical(prior))),"P09 stage dependency")
    check_recipe(obj,scope,impl,evidence,binding,read_blob)
    file_bytes=file_limit(stage,scope["clock"],cost)
    args=dict(read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child)
    inp=trial.inputs(arm,anchor,child,ch,path,scope,impl,evidence,prerequisites,**args)
    identity=unified.identity(trial.NAME,inp);runs=[]
    if db.execute("SELECT 1 FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone() is None:
        from p09_stage_major_admission import require_ready
        require_ready(db,arm,anchor,path,child,head,**args)
    def run():
        before=scratch_inventory(root)
        env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        out=run_json([sys.executable,str(WORKER),"worker",stage,str(path),str(root),c.canonical(source).decode(),c.canonical(scope).decode(),
            c.canonical(prior).decode(),binding.decode()],cwd=ROOT,env=env,limits=Limits(cost["wall_seconds"],cost["host_bytes"],1024**2,file_bytes))
        after=scratch_inventory(root)
        out["retained_new_pcm_bytes"]=retained_bytes(before,after)
        runs.append(out);observe(out)
        if out["status"]!="DONE":raise failure.ProcessFailure(out)
        return out["payload"]
    def measure_cost(z):
        out=runs[-1];return dict(wall_seconds=out["wall_seconds_ceiling"],host_bytes=out["wait4_peak_rss_bytes"],gpu_bytes=0,
            output_bytes=out["retained_new_pcm_bytes"]+len(c.canonical(z)),provider_calls=0)
    def terminal(raw):
        term=json.loads(raw);ev=read_blob(term["evidence_sha256"])
        if not isinstance(ev,bytes) or sha(ev)!=term["evidence_sha256"]:return False
        if term["requested_state"]=="DONE":
            o=json.loads(ev)
            if o["identity"]!=identity or o["observed"]!=term["observed"]:return False
        return verify_terminal(raw) is True
    z,term,ran=trial.invoke(db,arm,anchor,child,ch,path,scope,impl,evidence,prerequisites,head,**args,
        admit_attempt=admit_attempt,verify_inputs=lambda raw:raw==c.canonical(inp) and verify_inputs(raw) is True,
        run=run,validate=lambda z:validate(stage,root,path,source,scope,z,prior,binding,authorize_source),
        measure=measure_cost,publish_evidence=put,verify_terminal=terminal,durable_checkpoint=True)
    c.need(json.loads(read_blob(json.loads(term)["evidence_sha256"]))["payload_sha256"]==integrity.digest(z),"P09 terminal payload binding")
    return z,term,ran

if __name__=="__main__":
    c.need(len(sys.argv)==9 and sys.argv[1]=="worker","P09 fixed entry")
    worker(sys.argv[2],P(sys.argv[3]),P(sys.argv[4]),json.loads(sys.argv[5]),json.loads(sys.argv[6]),json.loads(sys.argv[7]),sys.argv[8].encode())
