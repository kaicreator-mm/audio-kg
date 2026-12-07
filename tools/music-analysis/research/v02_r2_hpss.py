"""R2 bounded HPSS input intervention on already paired B2 sources.
Baseline labels from pinned actual receipts. No original decode, no new resample,
no threshold change; harmonic-percussive is NOT vocal/instrument separation.
"""
import pathlib,sys,json,time,os,fcntl,shutil,unittest
import numpy as np
import librosa
import sap
import sap_v2_contract as c
import v02_local_intake as i
import v02_exposure_control as e
import v02_r1_retained as retained
import v02_tool_comparison as stft
import v02_capability_feedback as fb
from music_algorithms import channel,harmony
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path
RATE=22050
TASKS=(21,25,34,26,29,37)
RUNS=(("v02-b2-dev-21-24-244-4f2670be","8ea90698a863834248e7765ba73bf3fe62d4104e1a32c7e4e93017f6ba856a12"),("v02-b2-dev-25-40-244-5d23861b","3f63620d545b59e6a65c35068a13957d97e3e5d70cc45dc1e6edb676760dd8f5"))
def split(x):
    x=np.asarray(x,dtype=np.float32)
    c.need(x.ndim==1 and len(x)==20*RATE and np.isfinite(x).all(),"HPSS exact mono interval")
    D=librosa.stft(x,n_fft=2048,hop_length=512)
    H,Q=librosa.decompose.hpss(D,kernel_size=31,power=2.,margin=1.)
    h=librosa.istft(H,hop_length=512,length=len(x));q=librosa.istft(Q,hop_length=512,length=len(x))
    c.need(h.shape==q.shape==x.shape and np.isfinite(h).all() and np.isfinite(q).all(),"HPSS geometry")
    def power(v):return float(np.mean(v.astype(np.float64)**2))
    den=power(x)
    return h,dict(harmonic_energy_ratio=power(h)/den if den else None,percussive_energy_ratio=power(q)/den if den else None,relative_reconstruction_error=(power(x-h-q)/den)**.5 if den else 0.)
def observe(w,n):
    c.need(n in TASKS,"R2 exact development source")
    name,pin=RUNS[int(n>=25)];run=w/name
    z=e.load_pinned(run/"result.private.json",pin)
    wave=next(v for v in z["waves"] if n in v["ordinals"]);start=wave["ordinals"][0];d=run/("wave-"+str(start))
    cand=e.load_pinned(d/"candidate-tools/result.private.json",wave["candidate"]["result_sha256"])
    old=next(v["result"] for v in cand["rows"] if v["result"]["ordinal"]==n and v["result"]["section"]==0)
    r,obs,x,mp=retained.load_wave(w,n,0,d,wave["batch_sha256"],start)
    c.need(old["source_sha256"]==r["source_sha256"] and old["original_seal_sha256"]==r["seal"]["seal_sha256"] and old["original_mix_terminal_sha256"]==r["terminal_sha256"][1] and old["baseline_exact"] and old["interval"]==r["interval"],"R2 baseline lineage")
    mono,projection=channel.mean_mono(x)
    c.need(projection["retained_energy_ratio"] is None or projection["retained_energy_ratio"]>=.1,"mono cancellation")
    t=time.monotonic();h,split_metrics=split(mono);split_sec=time.monotonic()-t
    t=time.monotonic()
    if np.sqrt(np.mean(h*h))<1e-5:hc=np.zeros((12,1+len(h)//512))
    else:hc=librosa.feature.chroma_cqt(y=h,sr=RATE,hop_length=512)
    cqt_sec=time.monotonic()-t
    t=time.monotonic();hs=stft.stft_chroma(h);stft_sec=time.monotonic()-t
    starts=list(range(0,len(h),2*RATE));windows=list(zip(starts,starts[1:]+[len(h)]))
    lo,hi=r["interval"];rate=r["clock"]["sample_rate_hz"]
    def back(v):return lo if v==0 else hi if v==len(h) else min(hi,max(lo,sap.mapped(mp["target_start_frame"]+v,RATE,rate)))
    def rows(f):return [dict(start_frame=back(a),end_frame=back(b),label=None if v is None else list(v)) for a,b,v in harmony.predict_chords(f,windows,512)]
    candidates={"raw_cqt":old["fixed_rows"],"raw_stft":old["stft_rows"],"hpss_cqt":rows(hc),"hpss_stft":rows(hs)}
    for rr in candidates.values():fb.check_rows(rr,lo,hi)
    cov={k:sum(z["end_frame"]-z["start_frame"] for z in rr if z["label"] is not None)/(hi-lo) for k,rr in candidates.items()}
    pairs={a+"__"+b:fb.overlap(candidates[a],candidates[b],lo,hi) for a,b in (("raw_cqt","hpss_cqt"),("raw_stft","hpss_stft"),("hpss_cqt","hpss_stft"))}
    return dict(ordinal=n,source_sha256=r["source_sha256"],clock=r["clock"],interval=r["interval"],prior_candidate_sha256=wave["candidate"]["result_sha256"],prior_seal_sha256=r["seal"]["seal_sha256"],coverage=cov,comparison_native_frames=pairs,candidate_rows=candidates,split=split_metrics,seconds=dict(hpss=split_sec,cqt_feature_only=cqt_sec,stft_feature_only=stft_sec),native_decodes=0,resample_calls=0,independent_accuracy="NOT_ASSESSED",acceptedClaims=0)
def run(w,dest,head,admission,pin):
    a=json.loads(admission)
    c.need(i.digest(admission)==pin and a["head"]==head and a["ordinals"]==list(TASKS) and a["decision"]=="ADMIT_R2_HPSS_RETAINED" and a["calls"]==6 and a["wall_cap"]==480 and a["output_cap"]==6*262144,"R2 admission")
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh R2 output")
    lock=P(sap.read_json(w/"config-7f8ca05.json")["locks"]["akg_manual"]);c.need(lock.is_file() and not lock.is_symlink(),"manual lock")
    with lock.open("rb") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mem=int(next(x.split()[1] for x in P("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
        c.need(mem>=6*1024**3 and shutil.disk_usage(w).free>=1024**3,"R2 resources")
        dest.mkdir(mode=0o700);ap=i.write_private(dest/"admission.private.json",dict(controller=a,ram=mem))
        rows=[]
        for n in TASKS:
            o=run_json([sys.executable,str(P(__file__).resolve()),"worker",str(w),str(n)],cwd=P(__file__).resolve().parents[3],env=dict(os.environ,CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1"),limits=Limits(80,4*1024**3,262144,262144))
            i.write_private(dest/("attempt-%02d.json"%n),o);c.need(o["status"]=="DONE","R2 actual worker failure")
            z=o["payload"];c.need(z["ordinal"]==n and z["native_decodes"]==z["resample_calls"]==z["acceptedClaims"]==0,"R2 result scope")
            rows.append(dict(result=z,observed={k:o[k] for k in ("wall_seconds","wait4_peak_rss_bytes")}))
            print("R2_HPSS",n,z["coverage"],flush=True)
        obj=dict(format="audio-kg-r82-r2-hpss/1",head=head,admission_sha256=ap,rows=rows,acceptedClaims=0,heldout_decodes=0,independent_accuracy="NOT_ASSESSED")
        rp=i.write_private(dest/"result.private.json",obj)
        print("R2_RESULT",json.dumps(dict(result_sha256=rp,head=head,rows=[dict(ordinal=q["result"]["ordinal"],coverage=q["result"]["coverage"],comparison_native_frames=q["result"]["comparison_native_frames"],rate=q["result"]["clock"]["sample_rate_hz"],split=q["result"]["split"],seconds=q["result"]["seconds"],observed=q["observed"]) for q in rows],acceptedClaims=0,independent_accuracy="NOT_ASSESSED"),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_silence(self):
        h,m=split(np.zeros(20*RATE));self.assertFalse(h.any());self.assertEqual(m["relative_reconstruction_error"],0.)
    def test_mixture(self):
        t=np.arange(20*RATE)/RATE;x=.1*np.sin(2*np.pi*440*t);x[::11025]+=.3
        h,m=split(x);self.assertEqual(h.shape,x.shape);self.assertLess(m["relative_reconstruction_error"],1e-4);self.assertGreater(m["harmonic_energy_ratio"],0)
    def test_invalid(self):
        with self.assertRaises(ValueError):split(np.zeros(4*RATE))
        with self.assertRaises(ValueError):observe(P("."),61)
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    elif sys.argv[1]=="worker":print(json.dumps(observe(P(sys.argv[2]),int(sys.argv[3])),allow_nan=False,sort_keys=True))
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3],P(sys.argv[4]).read_bytes(),sys.argv[5])
