"""Scoped educational SiSEC18 reference evaluation of the pinned Demucs.
No production dispatch, training, upload, model download or GPU allocation.
Decode the official 5 AAC streams; use sum of decoded reference stems as
model input so the metric's additive-reference invariant holds exactly.
"""
import hashlib,importlib.metadata as md,json,os,pathlib,subprocess,sys,time,resource
import numpy as np
import torch
from demucs.pretrained import get_model
from demucs.apply import apply_model
from music_algorithms import separation
P=pathlib.Path
MODEL="955717e8"
MODEL_SHA="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"
MEMBERS=("test/AM Contra - Heart Peripheral.stem.mp4","test/Al James - Schoolboy Facination.stem.mp4")
def sha(p):
    with P(p).open("rb") as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
        return h.hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def decode(path):
    z=json.loads(subprocess.run(["ffprobe","-v","error","-select_streams","a","-show_entries","stream=sample_rate,channels,codec_name","-of","json",str(path)],capture_output=True,check=True,timeout=15).stdout)
    need(len(z["streams"])==5 and all(s["sample_rate"]=="44100" and s["channels"]==2 and s["codec_name"]=="aac" for s in z["streams"]),"reference stream geometry")
    arrays=[]
    for i in range(5):
        q=subprocess.run(["ffmpeg","-v","error","-nostdin","-xerror","-i",str(path),"-map",f"0:a:{i}","-c:a","pcm_f32le","-f","f32le","-"],capture_output=True,check=True,timeout=20)
        need(not q.stderr and len(q.stdout)%8==0 and 6*44100*8<=len(q.stdout)<=8*44100*8,"decoded reference bounds")
        x=np.frombuffer(q.stdout,dtype="<f4").reshape(-1,2).astype("float64");need(np.isfinite(x).all(),"finite reference");arrays.append(x)
    need(len({x.shape for x in arrays})==1,"aligned reference streams")
    # MUSDB STEMS ordering: mix, drums, bass, other, vocals.
    return arrays[0],dict(zip(("drums","bass","other","vocals"),arrays[1:]))
def evaluate(root,config):
    need(os.environ.get("CUDA_VISIBLE_DEVICES")=="" and not torch.cuda.is_available(),"CPU-only scope")
    g=json.loads(config.read_bytes())["gpu"]["demucs_whisper"];modelroot=P(g["root"])
    need(sha(P(sys.executable).resolve())==g["python_sha256"],"python pin")
    checkpoint=modelroot/"models"/"955717e8-8726e21a.th"
    need(sha(checkpoint)==MODEL_SHA and checkpoint.stat().st_size==84141911,"model pin")
    # Exact original coordinate runtime package pins.
    runtime=g["coordinate_runtime"]
    for name,pin in runtime["packages"].items():
        dist=md.distribution(name);need(dist.version==pin["version"],"package version "+name)
        rec=next((p for p in dist.files if str(p).endswith(".dist-info/RECORD")),None)
        need(rec is not None and sha(dist.locate_file(rec))==pin["record_sha256"],"package RECORD "+name)
        for p,h in pin.get("python_files",{}).items():need(sha(dist.locate_file(p))==h,"package file "+p)
    m=json.loads((root/"reference-manifest.json").read_text())
    need(m["source"]=="https://zenodo.org/records/3270814" and 1<=len(m["rows"])<=2 and tuple(x["member"] for x in m["rows"])==MEMBERS[:len(m["rows"])],"fixed reference selection")
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    torch.manual_seed(0)
    os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"]="1"
    t=time.monotonic();model=get_model(MODEL,repo=modelroot/"models");model.to("cpu").eval()
    need(model.samplerate==44100 and model.audio_channels==2 and set(model.sources)==set(separation.ROLES),"model geometry")
    load=time.monotonic()-t;rows=[]
    for row in m["rows"]:
        t=time.monotonic();p=root/row["local"];need(p.is_file() and sha(p)==row["sha256"] and p.stat().st_size==row["bytes"],"reference member pin")
        original,ref=decode(p);mix=sum(ref.values());x=torch.from_numpy(mix.T.astype("<f4"))
        mono=x.mean(0);mean=mono.mean();std=mono.std();need(float(std)>1e-6,"non-silent mix")
        start=time.monotonic()
        with torch.inference_mode():
            y=apply_model(model,((x-mean)/std)[None],device="cpu",shifts=0,split=True,overlap=.25,segment=5,num_workers=0,progress=False)[0]*std+mean
        inference=time.monotonic()-start
        estimated={k:y[i].T.contiguous().numpy().astype("float64") for i,k in enumerate(model.sources)}
        metrics=separation.evaluate(mix,estimated,ref);baseline={k:separation.si_sdr(ref[k],mix) for k in separation.ROLES}
        compression_delta=float(np.sum((original-mix)**2)/np.sum(mix**2))
        z=dict(member=row["member"],input_sha256=row["sha256"],sample_rate=44100,frames=len(mix),channels=2,
            original_aac_mix_relative_residual=compression_delta,baseline=baseline,metrics=metrics,inference_seconds=inference,
            wall_seconds=time.monotonic()-t,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,acceptedClaims=0)
        rows.append(z);print(json.dumps(z,allow_nan=False),flush=True)
    result=dict(format="audio-kg-sisec18-reference-evaluation/1",scope="educational evaluation only; fixed test excerpt selection; AAC-decoded references; checkpoint training overlap not established; no commercial or production claim",
        model=MODEL,checkpoint_sha256=MODEL_SHA,device="cpu",threads=4,segment_seconds=5,shifts=0,overlap=.25,model_load_seconds=load,reference_manifest=m,rows=rows,acceptedClaims=0)
    (root/"reference-result.json").write_text(json.dumps(result,sort_keys=True,allow_nan=False));print("REFERENCE_RESULT",json.dumps(result,allow_nan=False),flush=True)
if __name__=="__main__":evaluate(P(sys.argv[1]),P(sys.argv[2]))
