"""One admitted full song, CPU separator and bounded native-clock P05 blocks.
All roles remain estimated candidates, not canonical vocal/stem truth.
"""
import os,sys,pathlib,json,subprocess,hashlib
import numpy as np
import sap
import sap_v2_contract as c
import v02_e08_sap_witness as witness
from music_algorithms import resampling,separation,alignment,local_voicing
from song_assets import p05_feature_payload as p05,p05_sap_projection as projection
P=pathlib.Path
COHORT="57606f1933f8a38384adce5c5f199547f0e1ad483c5944c57f52c39607546a2a"
MODEL="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"
def intervals(n,r):
    whole=n//r*r
    return [(a,min(a+8*r,whole)) for a in range(0,whole,8*r)],whole
def main(action,request,h,folder):
    z=witness.pin(request,h);w=P(z["runtime"])
    c.need(z["format"]=="audio-kg-d03-full-cpu/1" and ((z["admission_comment"]==7520039848 and z["ordinal"] in (4,12)) or (z["admission_comment"]==7520403311 and z["ordinal"] in (10,17,13)) or (z["admission_comment"]==7520847881 and z["ordinal"] in (18,15)) or (z["admission_comment"]==7521308781 and z["ordinal"] in (9,7,14)) or (z["admission_comment"]==7521741477 and z["ordinal"] in (2,16,19)) or (z["admission_comment"]==7522274239 and z["ordinal"] in (3,8)) or (z["admission_comment"]==7522726915 and z["ordinal"] in (11,5))),"D03 whole scope")
    cohort=witness.pin(w/"v02-r1-e08-sap-cumulative-244-a9ab9245.json",COHORT)
    c.need(cohort["valid_sap"]==18 and cohort["final_access"]==0,"D03 fixed cohort")
    n=z["ordinal"]
    original=witness.pin(w/("v02-r1-e08-sap-batch-315-eede806c" if n in (2,3) else "v02-r1-e08-sap-suffix-315-ae0d7bed")/"requests"/("%02d.json"%n),z["original_request_sha256"])
    src,source,native,x,pp,mm,pt,mt=witness.inputs(original)
    clock=pp["prepared"]["clock"];r=clock["sample_rate_hz"];N=clock["frame_count"];ch=clock["source_channels"]
    c.need(8*r<=N<=360*r and ch==2 and r=={4:44100,12:48000,10:44100,17:44100,13:44100,18:44100,15:44100,9:44100,7:44100,14:44100,2:44100,16:44100,19:48000,3:44100,8:48000,11:44100,5:48000}[n],"D03 whole bounds")
    cfg=w/"config-7f8ca05.json";c.need(sap.file_sha(cfg)==z["config_sha256"],"D03 config")
    modelcfg=json.loads(cfg.read_bytes())["gpu"]["demucs_whisper"]
    model,forward=resampling.resample_pcm(x,r,44100)
    if ch==1:model=np.repeat(model,2,axis=1)
    c.need(model.nbytes<=128*1024**2-4096,"model input cap")
    raw=memoryview(model).cast("B");input_sha=hashlib.sha256(raw).hexdigest()
    if action=="run":
        env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="4",MKL_NUM_THREADS="4",OPENBLAS_NUM_THREADS="4",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        subprocess.run([modelcfg["python"],str(P(__file__).with_name("v02_d03_stream_model.py")),str(cfg),str(len(model)),input_sha,str(folder)],input=raw,env=env,check=True,timeout=450)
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
