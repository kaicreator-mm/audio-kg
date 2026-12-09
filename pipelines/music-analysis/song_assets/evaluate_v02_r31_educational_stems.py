"""One existing educational multitrack excerpt, two correlated mixture inputs."""
import argparse,pathlib,os,subprocess,tempfile,time,json,resource
import numpy as np
from evaluate_v02_r31_new_source_pilot import canonical,sha,need,parse,digest,WORKER,MODEL
from music_algorithms.vocal_mixture_reference import score
STEM="5e0f133467dd04a2de18f994aec8f0bca419de6e7ba6f963bf37c46198444cb8"
MANIFEST="233bb2d5acc5472480dae631753500e79b7e9024b3312892c3d9f59b9b60c3d9"
CFG="9d0e17a9274b52b94c039d7d639add829ccff881e2e7df0ef3841b17d6f10808"
FF="bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6"
def run(w,out):
    start=time.monotonic();root=w/"sisec18-educational.8sD7zO/references";p=root/"reference-01.stem.mp4";ff=pathlib.Path("/usr/bin/ffmpeg")
    need(digest(p)==STEM and digest(root/"reference-manifest.json")==MANIFEST and digest(ff)==FF,"reference pins")
    cfg=w/"config-7f8ca05.json";need(digest(cfg)==CFG,"config pin");g=parse(cfg.read_bytes(),4194304)["gpu"]["demucs_whisper"]
    worker=w/"v02-r2-vocal-pair-341-7543466270/separate_cpu.py";need(digest(worker)==WORKER and digest(pathlib.Path(g["python"]))==g["python_sha256"] and digest(pathlib.Path(g["root"])/"models/955717e8-8726e21a.th")==MODEL,"worker model pins")
    data={};pins={}
    for i,name in enumerate(("mix","drums","bass","other","vocals")):
        z=subprocess.run([str(ff),"-v","error","-nostdin","-xerror","-i",str(p),"-map",f"0:a:{i}","-c:a","pcm_f32le","-f","f32le","-"],capture_output=True,check=True,timeout=20)
        need(not z.stderr and len(z.stdout)==300032*8,"decoded geometry")
        y=np.frombuffer(z.stdout,dtype="<f4").reshape(-1,2);need(np.isfinite(y).all(),"decoded finite");data[name]=y.astype(float);pins[name]=sha(z.stdout)
    rv=data["vocals"];ro=data["drums"]+data["bass"]+data["other"];m=(rv+ro).astype("<f4");cases=[("decoded_stem_sum",m),("encoded_mix",data["mix"].astype("<f4"))]
    rows=[]
    with tempfile.TemporaryDirectory(prefix="r31-reference-mixture-",dir=out.parent) as td:
        d=pathlib.Path(td);clips=[]
        for name,x in cases:
            b=x.tobytes();(d/(name+"-mix.f32")).write_bytes(b);clips.append(dict(id=name,input_sha256=sha(b),frames=len(x)))
        plan=dict(clips=clips,model_sha256=MODEL,worker_sha256=WORKER)
        (d/"plan.json").write_bytes(canonical(plan))
        env=os.environ|{"CUDA_VISIBLE_DEVICES":"","OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","OPENBLAS_NUM_THREADS":"4","TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD":"1","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}
        t=time.monotonic();subprocess.run([g["python"],"-B",str(worker),str(d),json.dumps(g)],env=env,check=True,timeout=120);sep_s=time.monotonic()-t
        s=parse((d/"separation.json").read_bytes(),65536);need(s["model_load_count"]==1 and not s["gpu"] and len(s["rows"])==2,"worker")
        t=time.process_time()
        for (name,x),clip,r in zip(cases,clips,s["rows"]):
            need(name==r["id"],"case id")
            def role(k):
                b=(d/(name+"-"+k+".f32")).read_bytes();need(len(b)==300032*8 and sha(b)==r[k+"_sha256"],"role pin");return np.frombuffer(b,dtype="<f4").reshape(-1,2)
            q=score(x,role("vocals"),role("residual"),rv,ro)
            rows.append(dict(case=name,clip=clip,separation=r,reference_semantics="ADDITIVE_DECODED_STEMS" if name=="decoded_stem_sum" else "ENCODED_MIX_REFERENCE_MISMATCH",metrics=q))
        cpu=time.process_time()-t;tmp=sum(x.stat().st_size for x in d.iterdir() if x.is_file())
    need(not d.exists(),"scratch release")
    q=dict(format="audio-kg-r31-educational-stem-reference-result/1",scope="EXPOSED_EDUCATIONAL_SINGLE_EXCERPT_DEV_ONLY",source_sha256=STEM,manifest_sha256=MANIFEST,ffmpeg_sha256=FF,config_sha256=CFG,decoded_sha256=pins,frames=300032,rate=44100,rows=rows,model_load_count=1,separation_wall_seconds=sep_s,diagnostic_cpu_seconds=cpu,total_wall_seconds=time.monotonic()-start,peak_parent_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,temporary_bytes=tmp,scratch_released=True,new_pcm_cache_bytes=0,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
    b=canonical(q)
    with out.open("xb") as f:f.write(b)
    print("RESULT",sha(b),len(b),b.decode(),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
