"""One admitted full song, CPU separator and bounded native-clock P05 blocks.
All roles remain estimated candidates, not canonical vocal/stem truth.
"""
import os,sys,pathlib,json,subprocess,hashlib
import numpy as np
import sap
import sap_v2_contract as c
import v02_durable_job as j
from music_algorithms import resampling,separation,alignment,local_voicing
from song_assets import p05_feature_payload as p05,p05_sap_projection as projection
P=pathlib.Path

MODEL="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"
def intervals(n,r):
    whole=n//r*r
    return [(a,min(a+8*r,whole)) for a in range(0,whole,8*r)],whole
def pin(p,h):
    c.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"exact retained receipt")
    return json.loads(p.read_bytes())
def scope(z,a):
    c.need(z["format"]=="audio-kg-d03-retained-full-batch/2" and a["format"]=="audio-kg-d03-local-admission/1" and a["scope"]=="CPU_FULL_CANDIDATE" and a["execution_authorized"] is True and a["acceptedClaims"]==0 and z["batch"]==a["batch"] and z["membership_sha256"]==a["membership_sha256"] and z["ordinal"] in a["members"] and z["admission_comment"]==a["comment_id"] and all(z[k]==a[k] for k in ("a02_sha256","p02_sha256","mix_sha256","config_sha256")),"D03 scope")
    c.need(len(a["members"])==len(set(a["members"]))<=2 and type(z["ordinal"]) is int and 1<=z["ordinal"]<=20,"D03 wave bound")
def inputs(z):
    a=pin(P(z["admission_path"]),z["admission_sha256"]);scope(z,a)
    n=z["ordinal"];ar=P(z["a02_root"]);pr=P(z["p02_root"]);mr=P(z["mix_root"])
    ac=pin(ar/"result.private.json",z["a02_sha256"]);pc=pin(pr/"result.private.json",z["p02_sha256"]);mc=pin(mr/"result.private.json",z["mix_sha256"])
    c.need(ac["membership_sha256"]==pc["membership_sha256"]==mc["membership_sha256"]==z["membership_sha256"] and ac["final_access"]==pc["final_access"]==mc["final_access"]==0,"cohort identity")
    row=next(x for x in ac["rows"] if x["ordinal"]==n);p=next(x for x in pc["rows"] if x["ordinal"]==n);m=next(x for x in mc["rows"] if x["ordinal"]==n)
    ad=ar/"job"/("clock-%02d"%n)/"1";pd=pr/"job"/("prepare-%02d"%n)/"1";md=mr/"job"/("full-mix-%02d"%n)/"1"
    at=pin(ad/"terminal.json",row["terminal_sha256"]);pt=pin(pd/"terminal.json",p["terminal_sha256"]);mt=pin(md/"terminal.json",m["terminal_sha256"])
    v=pin(ad/"outputs/clock.json",row["clock_sha256"]);pv=pin(pd/"outputs/result.json",p["result_sha256"]);mv=pin(md/"outputs/result.json",m["result_sha256"])
    c.need(all(t["state"]=="DONE" and t["worker_exit"]==t["validator_exit"]==0 for t in (at,pt,mt)) and row["status"]==v["status"]=="DONE" and p["quality_status"]==pv["quality_status"]=="MEASURED" and mv["source_sha256"]==v["source_sha256"] and mv["p02_receipt_sha256"]==pv["stage_receipt"]["receipt_sha256"]==p["stage_receipt_sha256"],"retained stage identity")
    native=v["receipt"];clock={k:native["timeline"][k] for k in ("frame_count","sample_rate_hz","source_channels")};r,N,ch=clock["sample_rate_hz"],clock["frame_count"],clock["source_channels"]
    c.need(8*r<=N<=360*r and ch==2 and r in (44100,48000),"D03 whole bounds")
    f=ad/"outputs/native.f32";c.need(j.digest(f)==native["decoded_pcm_sha256"]==at["artifacts"]["native.f32"]["sha256"] and f.stat().st_size==N*ch*4,"native PCM")
    return dict(content_sha256=v["source_sha256"]),clock,np.memmap(f,mode="r",dtype="<f4",shape=(N,ch))
def main(action,request,h,folder):
    z=pin(request,h);w=P(z["runtime"]);n=z["ordinal"]
    source,clock,x=inputs(z);r=clock["sample_rate_hz"];N=clock["frame_count"];ch=clock["source_channels"]
    cfg=w/"config-7f8ca05.json";c.need(sap.file_sha(cfg)==z["config_sha256"],"D03 config")
    modelcfg=json.loads(cfg.read_bytes())["gpu"]["demucs_whisper"]
    model,forward=resampling.resample_pcm(x,r,44100)
    if ch==1:model=np.repeat(model,2,axis=1)
    c.need(model.nbytes<=128*1024**2-4096,"model input cap")
    raw=memoryview(model).cast("B");input_sha=hashlib.sha256(raw).hexdigest()
    if action=="run":
        env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="4",MKL_NUM_THREADS="4",OPENBLAS_NUM_THREADS="4",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        if "recovery_budget" in z:
            from v02_e09_d03_wave_scope import model_seconds
            timeout=model_seconds(z,pin(P(z["admission_path"]),z["admission_sha256"]))
        else:
            c.need("recovery_budget" not in pin(P(z["admission_path"]),z["admission_sha256"]),"missing recovery budget")
            timeout=450
        subprocess.run([modelcfg["python"],str(P(__file__).with_name("v02_d03_stream_model.py")),str(cfg),str(len(model)),input_sha,str(folder)],input=raw,env=env,check=True,timeout=timeout)
    else:c.need(action=="verify","D03 action")
    c.need(not (folder/"model-input.npy").exists(),"no persistent model input duplicate")
    tracks={};stems={};back=None
    for k in p05.ROLES:
        f=folder/(k+".model.npy");a=np.load(f,mmap_mode="r",allow_pickle=False)
        c.need(a.shape==model.shape and a.dtype==np.float32 and np.isfinite(a).all(),"D03 estimated stem")
        stems[k]=dict(sha256=sap.file_sha(f),bytes=f.stat().st_size,rate=44100,frames=len(a),channels=2)
        if ch==1:a=np.mean(a,axis=1,keepdims=True,dtype=np.float32)
        y,back=resampling.resample_pcm(a,44100,r)
        # Rational round-trip may differ by one native frame; no invented tail.
        c.need(abs(len(y)-N)<=1 and y.shape[1]==ch,"native stem geometry")
        tracks[k]=y
    available=min([N]+[len(v) for v in tracks.values()])
    blocks,whole=intervals(available,r)
    schema=json.loads((P(z["contract"])/"records.schema.json").read_bytes())
    rows=[];me=0.;re=0.
    for a,b in blocks:
        t={k:np.ascontiguousarray(v[a:b],dtype="<f4") for k,v in tracks.items()}
        raw,arrays=p05.build(t,r,a,b,minimum_rms=1/32768,voicing_policy=local_voicing.POLICY)
        assets,events=projection.project(raw,arrays,payload_sha=sap.digest(raw),source_sha=source["content_sha256"],clock=clock,provenance_id="d03-cpu-whole-candidate",record_schema=schema,authorize=lambda ss,ph,cl,iv:(ss,ph,cl,iv)==(source["content_sha256"],sap.digest(raw),clock,[a,b]))
        d=folder/"blocks"/("%09d"%a)
        for k,data in assets.items():
            f=d/k
            if action=="run":f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
            else:c.need(f.read_bytes()==data,"D03 block drift")
        obj=json.loads(raw);diag=separation.evaluate(x[a:b],t)["reconstruction"];me+=diag["mix_energy"];re+=diag["residual_energy"]
        rows.append(dict(interval=[a,b],feature_sha256=sap.digest(raw),frames=len(obj["frames"]),valid_frames=int(sum(v["valid"] for v in obj["frames"])),notes=len(events.get("note",[])),activity=len(events["activity"]),assets={k:sap.digest(v) for k,v in assets.items()}))
    lag=alignment.correlate_channels(x[:r],sum(v[:r] for v in tracks.values()),min(r//20,2400),0)
    out=dict(format="audio-kg-d03-full-cpu-result/1",ordinal=n,source_sha256=source["content_sha256"],clock=clock,model_sha256=MODEL,model_device="CPU",model_calls=1,model_input_sha256=input_sha,model_input_encoding="f32le-interleaved-stereo-44100",model_input_persisted_bytes=0,stem_assets=stems,forward=forward,back=back,channel_mapping="DUPLICATE_MONO_THEN_MEAN" if ch==1 else "PRESERVE_STEREO",stem_model_interval=[0,len(model)],native_available_frames=available,feature_interval=[0,whole],unobserved_tail_frames=N-whole,blocks=rows,paired_frames=sum(v["frames"] for v in rows),valid_frames=sum(v["valid_frames"] for v in rows),note_candidates=sum(v["notes"] for v in rows),activity_events=sum(v["activity"] for v in rows),relative_residual=re/me if me else None,lag=lag,reference_quality="NOT_ASSESSED",individual_stem_alignment="NOT_ASSESSED",rights="UNKNOWN",acceptedClaims=0,final_access=0,new_decode_calls=0,gpu_calls=0,provider_calls=0)
    if action=="run":(folder/"result.json").write_bytes(c.canonical(out))
    else:c.need(json.loads((folder/"result.json").read_bytes())==out,"D03 whole result drift")
if __name__=="__main__":main(sys.argv[1],P(sys.argv[2]),sys.argv[3],P(os.environ["AUDIO_KG_ATTEMPT_DIR"]))
