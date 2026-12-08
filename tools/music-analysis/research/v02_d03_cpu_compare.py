"""D03 scoped native-clock mix vs estimated vocal; no truth or SAP role promotion."""
import sys,os,pathlib,json,subprocess,hashlib
import numpy as np
import sap
import sap_v2_contract as c
import v02_e08_sap_witness as witness
from music_algorithms import resampling,separation,alignment,local_voicing,vocal_frames
from song_assets import p05_feature_payload as p05,p05_sap_projection as projection
P=pathlib.Path
COHORT="57606f1933f8a38384adce5c5f199547f0e1ad483c5944c57f52c39607546a2a"
def paired_pitch(m,v):
    """Same frame order, candidate agreement only; JSON-native metrics."""
    c.need(len(m)==len(v)>0,"D03 paired frame count")
    both=[]
    for a,b in zip(m,v):
        if a["valid"] and b["valid"]:
            c.need(all(np.isfinite(q["f0_hz"]) and q["f0_hz"]>0 for q in (a,b)),"D03 valid pitch value")
            both.append(1200*np.log2(a["f0_hz"]/b["f0_hz"]))
    return dict(paired_frames=len(m),mix_valid=int(sum(a["valid"] for a in m)),
                estimated_vocal_valid=int(sum(a["valid"] for a in v)),both_valid=len(both),
                within_50_cents=int(sum(abs(x)<=50 for x in both)),
                octave_disagreement=int(sum(abs(abs(x)-1200)<=100 for x in both)))
def main(action,request,pin,folder):
    z=witness.pin(request,pin);w=P(z["runtime"]);n=z["ordinal"]
    c.need(z["format"]=="audio-kg-d03-cpu-compare/1" and z["admission_comment"] in (7519202885,7519310823) and n in (1,2,3),"D03 scope")
    cum=witness.pin(w/"v02-r1-e08-sap-cumulative-244-a9ab9245.json",COHORT)
    c.need(cum["fixed"]==20 and cum["valid_sap"]==18 and cum["final_access"]==0,"D03 cohort")
    old=w/("v02-r1-e08-sap-witness-315-6c6a69cf/request.json" if n==1 else "v02-r1-e08-sap-batch-315-eede806c/requests/%02d.json"%n)
    original=witness.pin(old,z["original_request_sha256"]);src,source,native,x,pp,mm,pt,mt=witness.inputs(original)
    clock=pp["prepared"]["clock"];r=clock["sample_rate_hz"];N=clock["frame_count"];ch=clock["source_channels"]
    start=(N//(3*r))*r;end=start+8*r;c.need(end<=N,"D03 bounds")
    mix=np.ascontiguousarray(x[start:end],dtype="<f4")
    model,forward=resampling.resample_pcm(mix,r,44100,max_bytes=4*1024**2)
    forward["filter_context"]="selected native excerpt"
    if ch==1:model=np.repeat(model,2,axis=1)
    cfg=w/"config-7f8ca05.json";c.need(sap.file_sha(cfg)==z["config_sha256"],"D03 config")
    modelcfg=json.loads(cfg.read_bytes())["gpu"]["demucs_whisper"]
    recover=z["admission_comment"]==7519310823 and n==1
    modelroot=folder
    if recover:
        failed=w/"v02-r1-e08-d03-cpu-315-17da08f8-r1"
        a=failed/"job/d03-cpu-01/1"
        terminal=witness.pin(a/"terminal.json","0c69e6a1d0ca716d206e710eed9cf87ea7b9f231a23b9360b868439e50261198")
        prior=witness.pin(failed/"requests/01.json","2e7de8bca6f938d36ea6ee81d9f6dcee96b4f2fd87c580b38f5f924906aa3f15")
        c.need(terminal["state"]=="FAILED" and prior["ordinal"]==n and prior["original_request_sha256"]==z["original_request_sha256"] and prior["config_sha256"]==z["config_sha256"],"D03 recovery origin")
        modelroot=a/"outputs"
    if action=="run" and not recover:
        np.save(folder/"model-input.npy",model,allow_pickle=False)
        env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="4",MKL_NUM_THREADS="4",OPENBLAS_NUM_THREADS="4",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        subprocess.run([modelcfg["python"],str(P(__file__).with_name("v02_d03_cpu_model.py")),str(cfg),str(folder/"model-input.npy"),str(folder)],env=env,check=True,timeout=180)
    else:c.need(action=="verify" or (recover and action=="run"),"D03 action")
    c.need(np.array_equal(np.load(modelroot/"model-input.npy",allow_pickle=False),model),"D03 input mapping")
    tracks={};back=None
    for k in p05.ROLES:
        a=np.load(modelroot/(k+".model.npy"),allow_pickle=False);c.need(a.shape==model.shape and a.dtype==np.float32 and np.isfinite(a).all(),"D03 model stem")
        if ch==1:a=np.mean(a,axis=1,keepdims=True,dtype=np.float32)
        y,back=resampling.resample_pcm(a,44100,r,max_bytes=4*1024**2);back["filter_context"]="selected estimated stem excerpt"
        c.need(y.shape==mix.shape,"D03 stem geometry");tracks[k]=y
    # Existing P05 calculation on identical native excerpt. Verification replays
    # numerical observations only, never model inference.
    raw,arrays=p05.build(tracks,r,start,end,minimum_rms=1/32768,voicing_policy=local_voicing.POLICY)
    schema=json.loads((P(z["contract"])/"records.schema.json").read_bytes())
    assets,events=projection.project(raw,arrays,payload_sha=sap.digest(raw),source_sha=source["content_sha256"],clock=clock,provenance_id="d03-cpu-candidate",record_schema=schema,authorize=lambda a,b,d,e:(a,b,d,e)==(source["content_sha256"],sap.digest(raw),clock,[start,end]))
    y,_=resampling.resample_pcm(mix,r,16000,max_bytes=2*1024**2)
    rows,_,_,_=vocal_frames.observe(y,16000,minimum_rms=1/32768,voicing_policy=local_voicing.POLICY)
    m=[f for a in rows for f in a["frames"]];v=json.loads(raw)["frames"];c.need(len(m)==len(v)==224,"D03 paired frames")
    paired=paired_pitch(m,v)
    diag=separation.evaluate(mix,tracks);recon=sum(tracks.values())
    lag=alignment.correlate_channels(mix[:r],recon[:r],min(r//20,2400),start)
    out=dict(format="audio-kg-d03-cpu-comparison-result/1",ordinal=n,source_sha256=source["content_sha256"],clock=clock,interval=[start,end],native_pcm_sha256=native["decoded_pcm_sha256"],p02_receipt_sha256=mm["input"]["p02_receipt_sha256"],model_sha256="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4",model_device="CPU",model_calls=1,new_model_calls=0 if recover else 1,mode="RETAINED_FAILED_ATTEMPT_CANDIDATE" if recover else "ACTUAL_FIRST_ATTEMPT",forward=forward,back=back,channel_mapping="DUPLICATE_MONO_THEN_MEAN" if ch==1 else "PRESERVE_STEREO",reconstruction=diag,lag=lag,**paired,note_candidates=len(events.get("note",[])),activity_events=len(events["activity"]),estimated_stem_energy={k:float(np.mean(v.astype("float64")**2)) for k,v in tracks.items()},feature_sha256=sap.digest(raw),reference_quality="NOT_ASSESSED",individual_stem_alignment="NOT_ASSESSED",rights="UNKNOWN",acceptedClaims=0,final_access=0,new_decode_calls=0,gpu_calls=0,provider_calls=0)
    for k,b in assets.items():
        f=folder/k
        if recover:c.need((modelroot/k).read_bytes()==b,"D03 original retained feature drift")
        if action=="run":f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b)
        else:c.need(f.read_bytes()==b,"D03 feature drift")
    if action=="run":(folder/"result.json").write_bytes(c.canonical(out))
    else:c.need(json.loads((folder/"result.json").read_bytes())==out,"D03 result drift")
if __name__=="__main__":main(sys.argv[1],P(sys.argv[2]),sys.argv[3],P(os.environ["AUDIO_KG_ATTEMPT_DIR"]))
