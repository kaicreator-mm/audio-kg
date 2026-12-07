"""R8.2 second development batch: fixed baseline plus actual STFT and adaptive CQT
candidates on source-bound retained PCM. No production or music-truth promotion.
"""
import pathlib,sys,json,time,os,hashlib,unittest
import numpy as np
import sap
import sap_v2_contract as c
import v02_local_intake as i
import v02_exposure_control as e
import v02_r1_retained as retained
import v02_tool_comparison as stft
import r04_matched_strategy as matched
from music_algorithms import channel,features,periodicity,harmony,rhythm
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path
STARTS=(21,25,29,33,37)
def tasks(start):
    c.need(start in STARTS,"second batch exact wave start")
    return tuple((n,0) for n in range(start,start+4))+((start,1),(start,2))
TASKS=tasks(21)
RATE=22050
def scope(n,k,start=21):
    c.need((n,k) in tasks(start),"second batch exact development scope")
def labels(rows):
    return [dict(start_frame=a,end_frame=b,label=list(v) if v is not None else None) for a,b,v in rows]
def observe(w,d,pin,n,k,start):
    scope(n,k,start)
    c.need(d.name=="wave-"+str(start),"paired wave path")
    r,old,x,mp=retained.load_wave(w,n,k,d,pin,start)
    mono,projection=channel.mean_mono(x)
    c.need(projection["retained_energy_ratio"] is None or projection["retained_energy_ratio"]>=.1,"candidate mono cancellation")
    t=time.monotonic();chroma,beats,hop=features.observe(mono,RATE);peaks=periodicity.candidates(x,RATE)
    cqt_sec=time.monotonic()-t
    lo,hi=retained.bound(r["clock"],k);R=r["clock"]["sample_rate_hz"]
    def back(v):return lo if v==0 else hi if v==len(x) else min(hi,max(lo,sap.mapped(mp["target_start_frame"]+v,RATE,R)))
    starts=list(range(0,len(x),2*RATE))
    windows=list(zip(starts,starts[1:]+[len(x)]))
    fixed=harmony.predict_chords(chroma,windows,hop)
    digest=i.digest(np.ascontiguousarray(chroma).tobytes())
    if k==0:
        native=[dict(start_frame=back(a),end_frame=back(b),label=None if z is None else list(z),state="ABSTAIN" if z is None else "CANDIDATE") for a,b,z in fixed]
        c.need(old["feature"]["sha256"]==digest and old["chords"]==native and old["beats"]==sorted(set(back(v) for v in beats if back(v)<hi)) and old["periodicity"]==peaks,"second batch historical exact baseline")
    t=time.monotonic();alt=stft.stft_chroma(mono);stft_sec=time.monotonic()-t
    alternative=harmony.predict_chords(alt,windows,hop)
    pair=matched.compare(chroma,beats,peaks,len(x),hop)
    choice=rhythm.choose(dict(sample_rate_hz=RATE,frame_count=len(x),source_channels=1),beats,peaks)
    adaptive=harmony.predict_chords(chroma,choice["windows"],hop) if pair["supplement_executed"] else fixed
    def rows(v):return [dict(start_frame=back(a),end_frame=back(b),label=list(z) if z is not None else None) for a,b,z in v]
    return dict(ordinal=n,section=k,source_sha256=r["source_sha256"],clock=r["clock"],interval=[lo,hi],original_seal_sha256=r["seal"]["seal_sha256"],original_mix_terminal_sha256=r["terminal_sha256"][1],baseline_exact=(k==0),cqt_feature_sha256=digest,stft_feature_sha256=i.digest(np.ascontiguousarray(alt).tobytes()),fixed=stft.summarize(fixed,len(x)),stft=stft.summarize(alternative,len(x)),adaptive=pair,stft_disagreement_frames=sum(b-a for (a,b,v),(_,_,z) in zip(fixed,alternative) if v!=z),fixed_rows=rows(fixed),stft_rows=rows(alternative),adaptive_rows=rows(adaptive),cqt_feature_beat_periodicity_seconds=cqt_sec,stft_feature_only_seconds=stft_sec,native_decodes=0,resample_calls=0,independent_accuracy="NOT_ASSESSED",acceptedClaims=0)
def run(w,d,pin,head,start=21):
    batch=e.load_pinned(d/"batch-result.json",pin)
    c.need(len(batch["rows"])==4,"exact four native rows")
    target=d/"candidate-tools";target.mkdir(mode=0o700)
    results=[]
    for n,k in tasks(start):
        o=run_json([sys.executable,str(P(__file__).resolve()),"worker",str(w),str(d),pin,str(n),str(k),str(start)],cwd=P(__file__).resolve().parents[3],env=dict(os.environ,CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1"),limits=Limits(80,4*1024**3,262144,262144))
        i.write_private(target/("attempt-%02d-%d.json"%(n,k)),o)
        c.need(o["status"]=="DONE","second batch candidate failure")
        z=o["payload"]
        c.need(z["ordinal"]==n and z["section"]==k and z["source_sha256"]==batch["rows"][n-start]["source_sha256"] and z["baseline_exact"]==(k==0) and z["native_decodes"]==z["resample_calls"]==z["acceptedClaims"]==0,"candidate lineage")
        results.append(dict(result=z,observed={q:o[q] for q in ("wall_seconds","wait4_peak_rss_bytes","stdout_bytes_observed","stderr_bytes_observed")}))
        print("BATCH2_TOOL_DONE",n,k,z["fixed"]["coverage"],z["stft"]["coverage"],z["adaptive"]["adaptive"]["coverage"],flush=True)
    obj=dict(format="audio-kg-r82-batch2-candidate/1",head=head,batch_sha256=pin,rows=results,independent_accuracy="NOT_ASSESSED",acceptedClaims=0)
    return dict(result_sha256=i.write_private(target/"result.private.json",obj),calls=len(results),rows=[dict(ordinal=z["result"]["ordinal"],section=z["result"]["section"],fixed=z["result"]["fixed"]["coverage"],stft=z["result"]["stft"]["coverage"],adaptive=z["result"]["adaptive"]["adaptive"]["coverage"],route=z["result"]["adaptive"]["route"],disagreement=z["result"]["stft_disagreement_frames"],wall_seconds=z["observed"]["wall_seconds"],peak_rss=z["observed"]["wait4_peak_rss_bytes"]) for z in results])
class Tests(unittest.TestCase):
    def test_scope(self):
        for n,k in TASKS:scope(n,k)
        for n,k in ((20,0),(25,0),(22,1),(61,0)):
            with self.assertRaises(ValueError):scope(n,k)
    def test_continuation(self):
        for start in STARTS:
            self.assertEqual(len(tasks(start)),6)
            for n,k in tasks(start):scope(n,k,start)
            with self.assertRaises(ValueError):scope(start+4,0,start)
        with self.assertRaises(ValueError):tasks(41)
    def test_geometry(self):
        import p09_native_batch_control as b
        clock=dict(sample_rate_hz=48000,frame_count=48000*229,source_channels=2)
        a=dict(format="audio-kg-r82-development-wave/1",clock=clock,ordinal=23,acceptedClaims=0)
        b.batch_clock_gate(clock,geometry_profile="R82_DEV_21_24",authority=a)
        b.batch_clock_gate(clock,geometry_profile="R82_DEV_25_40",authority=dict(a,ordinal=26))
        with self.assertRaises(ValueError):b.batch_clock_gate(clock,geometry_profile="R82_DEV_25_40",authority=dict(a,ordinal=27))
        for bad in (dict(a,ordinal=24),dict(a,ordinal=61),None):
            with self.assertRaises(ValueError):b.batch_clock_gate(clock,geometry_profile="R82_DEV_21_24",authority=bad)
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:print(json.dumps(observe(P(sys.argv[2]),P(sys.argv[3]),sys.argv[4],int(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7])),allow_nan=False,sort_keys=True))
