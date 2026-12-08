"""R3 whole-song matched structure on five predeclared B3 retained sources."""
import pathlib,sys,json,time,os,fcntl,shutil,unittest
import numpy as np
import librosa
import sap
import sap_v2_contract as c
import v02_local_intake as i
import v02_exposure_control as e
import v02_r1_retained as retained
import v02_tool_comparison as stft
import v02_batch3_feedback as fb
from music_algorithms import channel,recurrence,mix_energy,recurrence_sequences,recurrence_temporal
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path
RATE=22050
TASKS=(41,45,49,53,57)
RUN="v02-b3-dev-45-60-resume-244-d6fedc30"
PIN="160cb36a6710b4eeb705287d1eb1795b53da9f3fe9e8dd20d7eabb8100f465d9"
HEAD="d6fedc30a2434e5016208f27402ab8965f9a8db8"
def spec(w,n):
    c.need(n in TASKS,"whole-song dev scope")
    if n==41:return (w/"v02-b3-dev-41-60-244-0ca321d4/wave-41","0ca321d4302e1e5b02b37862b14fe9e207029e54",41,"35425f3b705d56a13722256eca0d422938b322e68d58e9308faf5057ebe57170","228b2fa2a6240496a706a2c863a20ff78a8b023b68be194d628d93dfd1a82473")
    z=e.load_pinned(w/RUN/"result.private.json",PIN)
    c.need(z["head"]==HEAD and z["acceptedClaims"]==z["heldout_decodes"]==0,"resume scope")
    wave=next(v for v in z["waves"] if n in v["ordinals"])
    start=wave["ordinals"][0];return (w/RUN/("wave-"+str(start)),HEAD,start,wave["batch_sha256"],wave["candidate"]["result_sha256"])
def map_structure(z,N,R,M):
    def back(v):return N if v==M else sap.mapped(v,RATE,R)
    q=json.loads(json.dumps(z))
    for b in q["blocks"]:b["interval"]=[back(v) for v in b["interval"]]
    for b in q["boundaries"]:b["frame"]=back(b["frame"])
    for b in q.get("repetition_pairs",[]):
        for k in ("a","b"):b[k]=[back(v) for v in b[k]]
    at=0
    for b in q["blocks"]:
        a,h=b["interval"];c.need(a==at and a<h<=N,"whole native tiling");at=h
    c.need(at==N,"whole native end")
    return q
def compare_structure(a,b):
    ba={q["frame"] for q in a["boundaries"]};bb={q["frame"] for q in b["boundaries"]}
    def pairs(x):return {(tuple(q["a"]),tuple(q["b"])) for q in x.get("repetition_pairs",[])}
    pa,pb=pairs(a),pairs(b)
    return dict(boundaries_agree=len(ba&bb),left_only=len(ba-bb),right_only=len(bb-ba),repetition_pairs_agree=len(pa&pb),left_repetition_pairs=len(pa),right_repetition_pairs=len(pb))
def observe(w,n):
    d,head,start,bpin,cpin=spec(w,n)
    prior=fb.load_wave(d,head,start,bpin,cpin)
    r,old,x,mp=retained.load_wave(w,n,0,d,bpin,start,whole=True)
    N=r["clock"]["frame_count"];R=r["clock"]["sample_rate_hz"];M=len(x)
    c.need(mp["source_start_frame"]==0 and mp["source_end_frame"]==N and mp["target_start_frame"]==0 and mp["target_end_frame"]==M and mp["target_rate_hz"]==RATE and M==sap.mapped(N,R,RATE),"whole PCM mapping")
    c.need(any(q["ordinal"]==n and q["section"]==0 and q["source_sha256"]==r["source_sha256"] for q in prior),"whole prior source")
    mono,projection=channel.mean_mono(x);c.need(projection["retained_energy_ratio"] is None or projection["retained_energy_ratio"]>=.1,"mono cancellation")
    t=time.monotonic()
    cqt=np.zeros((12,1+M//512)) if np.sqrt(np.mean(mono*mono))<1e-5 else librosa.feature.chroma_cqt(y=mono,sr=RATE,hop_length=512)
    cqt_sec=time.monotonic()-t
    t=time.monotonic();alt=stft.stft_chroma(mono,whole=True);stft_sec=time.monotonic()-t
    t=time.monotonic();a=recurrence.observe(cqt,RATE,512,M);b=recurrence.observe(alt,RATE,512,M)
    c.need([q["interval"] for q in a["blocks"]]==[q["interval"] for q in b["blocks"]],"matched recurrence grid")
    rec_sec=time.monotonic()-t
    t=time.monotonic();seq={k:recurrence_sequences.observe(v,RATE,512,M) for k,v in (("raw_cqt",cqt),("raw_stft",alt))};seq_sec=time.monotonic()-t
    for k,v in seq.items():
        for q in v["sequence_candidates"]:
            for key in ("a","b"):q[key]=[N if j==M else sap.mapped(j,RATE,R) for j in q[key]]
        c.need(min(40,v["high_pairs"])==len((a if k=="raw_cqt" else b)["repetition_pairs"]),"legacy repeat readback")
    t=time.monotonic();temporal={k:recurrence_temporal.observe(v,RATE,512,M) for k,v in (("raw_cqt",cqt),("raw_stft",alt))};temporal_sec=time.monotonic()-t
    for z in temporal.values():
        for key in ("matched_baseline","temporal"):
            for q in z[key]["sequence_candidates"]:
                for field in ("a","b"):q[field]=[N if j==M else sap.mapped(j,RATE,R) for j in q[field]]
    t=time.monotonic();en=mix_energy.observe(mono,[q["interval"] for q in a["blocks"]],RATE);energy_sec=time.monotonic()-t
    structs={k:map_structure(v,N,R,M) for k,v in (("raw_cqt",a),("raw_stft",b),("mix_energy",en))}
    prior_counts={k:sum(len(q["structures"][k]["boundaries"]) for q in prior if q["ordinal"]==n) for k in ("raw_cqt","raw_stft")}
    return dict(ordinal=n,clock=r["clock"],source_sha256=r["source_sha256"],interval=[0,N],target_frames=M,resampling_receipt_sha256=mp["resampling_receipt_sha256"],prior_candidate_sha256=cpin,prior_seal_sha256=r["seal"]["seal_sha256"],structures=structs,comparisons={k:compare_structure(structs["raw_cqt"],structs[k]) for k in ("raw_stft","mix_energy")},sequence_diagnostics=seq,temporal_diagnostics=temporal,prior_three_excerpt_boundary_counts=prior_counts,seconds=dict(cqt_only=cqt_sec,stft_only=stft_sec,recurrence_both=rec_sec,sequence_both=seq_sec,temporal_both=temporal_sec,mix_energy=energy_sec),native_decodes=0,resample_calls=0,acceptedClaims=0,independent_accuracy="NOT_ASSESSED")
def run(w,dest,head):
    c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    previous=e.load_pinned(w/"v02-r3-sequences-244-f143cf8f/result.private.json","f1b07e47e06da67a6103f841120bda55da7a2e8f26a190855094a31504f9af2a")
    c.need(previous["head"]=="f143cf8f67d6c6e29d52e2b92b351573693d8710" and [q["result"]["ordinal"] for q in previous["rows"]]==list(TASKS),"exact whole baseline")
    lock=P(sap.read_json(w/"config-7f8ca05.json")["locks"]["akg_manual"]);c.need(lock.is_file() and not lock.is_symlink(),"manual lock")
    with lock.open("rb") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mem=int(next(x.split()[1] for x in P("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
        c.need(mem>=6*1024**3 and shutil.disk_usage(w).free>=1024**3,"whole resources")
        dest.mkdir(mode=0o700);rows=[]
        for n in TASKS:
            o=run_json([sys.executable,str(P(__file__).resolve()),"worker",str(w),str(n)],cwd=P(__file__).resolve().parents[3],env=dict(os.environ,CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1"),limits=Limits(120,4*1024**3,262144,262144))
            i.write_private(dest/("attempt-%02d.json"%n),o);c.need(o["status"]=="DONE","whole worker")
            z=o["payload"];c.need(z["ordinal"]==n and z["native_decodes"]==z["resample_calls"]==z["acceptedClaims"]==0,"whole output scope")
            old=next(q["result"] for q in previous["rows"] if q["result"]["ordinal"]==n)
            c.need(all(z[k]==old[k] for k in ("source_sha256","clock","interval","target_frames","resampling_receipt_sha256","prior_candidate_sha256","prior_seal_sha256","structures","comparisons","sequence_diagnostics","prior_three_excerpt_boundary_counts")),"whole baseline exact nonregression")
            rows.append(dict(result=z,observed={k:o[k] for k in ("wall_seconds","wait4_peak_rss_bytes")}))
            print("WHOLE_DONE",n,flush=True)
        obj=dict(format="audio-kg-r82-r3-whole-structure/1",head=head,rows=rows,acceptedClaims=0,heldout_decodes=0,independent_accuracy="NOT_ASSESSED")
        pin=i.write_private(dest/"result.private.json",obj)
        print("WHOLE_RESULT "+json.dumps(dict(result_sha256=pin,head=head,rows=[dict(ordinal=q["result"]["ordinal"],duration_seconds=q["result"]["clock"]["frame_count"]/q["result"]["clock"]["sample_rate_hz"],counts={k:dict(blocks=len(v["blocks"]),boundaries=len(v["boundaries"]),repetition_pairs=len(v.get("repetition_pairs",[]))) for k,v in q["result"]["structures"].items()},comparisons=q["result"]["comparisons"],prior_three_excerpt_boundary_counts=q["result"]["prior_three_excerpt_boundary_counts"],sequence_diagnostics={k:{a:b for a,b in v.items() if a not in ("sequence_candidates","offset_observations")} for k,v in q["result"]["sequence_diagnostics"].items()},temporal_diagnostics={k:{**{a:b for a,b in v.items() if a not in ("matched_baseline","temporal")},**{a:{x:y for x,y in v[a].items() if x not in ("sequence_candidates","offset_observations")} for a in ("matched_baseline","temporal")}} for k,v in q["result"]["temporal_diagnostics"].items()},seconds=q["result"]["seconds"],observed=q["observed"]) for q in rows],acceptedClaims=0,independent_accuracy="NOT_ASSESSED"),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_energy(self):
        x=np.concatenate((np.ones(4*RATE)*.1,np.ones(4*RATE)*.4,np.ones(4*RATE)*.4))
        z=mix_energy.observe(x,[[0,4*RATE],[4*RATE,8*RATE],[8*RATE,12*RATE]],RATE)
        self.assertEqual([q["frame"] for q in z["boundaries"]],[4*RATE])
    def test_energy_invalid(self):
        with self.assertRaises(ValueError):mix_energy.observe(np.zeros(4*RATE),[[1,4*RATE]],RATE)
    def test_stft_whole(self):
        x=np.zeros(31*RATE,dtype=np.float32)
        with self.assertRaises(ValueError):stft.stft_chroma(x)
        z=stft.stft_chroma(x,whole=True);self.assertEqual(z.shape,(12,1+len(x)//512));self.assertFalse(z.any())
    def test_map(self):
        z=dict(blocks=[dict(interval=[0,3]),dict(interval=[3,5])],boundaries=[dict(frame=3)],repetition_pairs=[])
        q=map_structure(z,11,48000,5);self.assertEqual(q["blocks"][-1]["interval"][-1],11)
        self.assertEqual(q["boundaries"][0]["frame"],sap.mapped(3,RATE,48000))
    def test_compare(self):
        a=dict(boundaries=[dict(frame=1),dict(frame=2)],repetition_pairs=[]);b=dict(boundaries=[dict(frame=2),dict(frame=3)])
        self.assertEqual(compare_structure(a,b)["boundaries_agree"],1)
    def test_scope(self):
        with self.assertRaises(ValueError):spec(P("."),61)
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    elif sys.argv[1]=="worker":print(json.dumps(observe(P(sys.argv[2]),int(sys.argv[3])),sort_keys=True,allow_nan=False))
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
