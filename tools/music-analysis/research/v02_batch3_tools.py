"""B3 matched tool pipelines: raw fixed/adaptive and HPSS fixed candidates;
recurrence on the same chroma, not a new audio/feature computation.
All candidates source-local, no independent musical truth.
"""
import pathlib,sys,json,time,os,unittest
import numpy as np
import librosa
import sap
import sap_v2_contract as c
import v02_local_intake as i
import v02_exposure_control as e
import v02_r1_retained as retained
import v02_tool_comparison as stft
import v02_r2_hpss as hpss
import v02_capability_feedback as fb
import r04_matched_strategy as matched
from music_algorithms import channel,features,periodicity,harmony,rhythm,recurrence
from song_assets.pipeline_v2_local_process import Limits,run_json
P=pathlib.Path
RATE=22050
STARTS=(41,45,49,53,57)
ROUTES=("raw_cqt","raw_stft","adaptive_cqt","hpss_cqt","hpss_stft")
PAIRS=(("raw_cqt","raw_stft"),("raw_cqt","adaptive_cqt"),("raw_cqt","hpss_cqt"),("raw_stft","hpss_stft"),("hpss_cqt","hpss_stft"))
def tasks(start,partial=False):
    c.need(start in STARTS,"B3 exact wave scope")
    ords=[45,48] if partial and start==45 else list(range(start,start+4))
    return [(n,0) for n in ords]+[(start,1),(start,2)]
def observe(w,d,pin,n,k,start):
    partial=start==45 and len(e.load_pinned(d/"batch-result.json",pin)["rows"])==2
    c.need((n,k) in tasks(start,partial) and d.name=="wave-"+str(start),"B3 exact interval")
    return observe_retained(n,k,*retained.load_wave(w,n,k,d,pin,start))

def observe_retained(n,k,r,old,x,mp,*,conditional_audit=False):
    """Shared unchanged feature comparison on admitted retained PCM."""
    mono,projection=channel.mean_mono(x)
    c.need(projection["retained_energy_ratio"] is None or projection["retained_energy_ratio"]>=.1,"B3 mono cancellation")
    c.need(len(mono)==20*RATE,"B3 retained 20s")
    lo,hi=retained.bound(r["clock"],k);R=r["clock"]["sample_rate_hz"]
    def back(v):return lo if v==0 else hi if v==len(mono) else min(hi,max(lo,sap.mapped(mp["target_start_frame"]+v,RATE,R)))
    t=time.monotonic();chroma,beats,hop=features.observe(mono,RATE);peaks=periodicity.candidates(x,RATE);raw_cqt_sec=time.monotonic()-t
    starts=list(range(0,len(mono),2*RATE));windows=list(zip(starts,starts[1:]+[len(mono)]))
    fixed=harmony.predict_chords(chroma,windows,hop)
    digest=i.digest(np.ascontiguousarray(chroma).tobytes())
    if k==0:
        native=[dict(start_frame=back(a),end_frame=back(b),label=None if z is None else list(z),state="ABSTAIN" if z is None else "CANDIDATE") for a,b,z in fixed]
        c.need(old["feature"]["sha256"]==digest and old["chords"]==native and old["beats"]==sorted(set(back(v) for v in beats if back(v)<hi)) and old["periodicity"]==peaks,"B3 exact baseline")
    t=time.monotonic();alt=stft.stft_chroma(mono);raw_stft_sec=time.monotonic()-t
    def rows(v):return [dict(start_frame=back(a),end_frame=back(b),label=None if z is None else list(z)) for a,b,z in v]
    raw=dict(raw_cqt=rows(fixed),raw_stft=rows(harmony.predict_chords(alt,windows,hop)))
    calls=[]
    def enhance():
        nonlocal split,split_sec,hc,hc_sec,hs,hs_sec
        t=time.monotonic();h,split=hpss.split(mono);split_sec=time.monotonic()-t
        t=time.monotonic();hc=np.zeros((12,1+len(h)//512)) if np.sqrt(np.mean(h*h))<1e-5 else librosa.feature.chroma_cqt(y=h,sr=RATE,hop_length=512);hc_sec=time.monotonic()-t
        t=time.monotonic();hs=stft.stft_chroma(h);hs_sec=time.monotonic()-t
        calls.append(1)
        return dict(hpss_cqt=rows(harmony.predict_chords(hc,windows,hop)),hpss_stft=rows(harmony.predict_chords(hs,windows,hop)))
    split=split_sec=hc=hc_sec=hs=hs_sec=None
    gap=None
    if conditional_audit:
        import v02_r4_gap_policy as policy
        from v02_cost_policy import compare
        t=time.monotonic();z=policy.execute(raw,lo,hi,enhance);elapsed=time.monotonic()-t
        if z["selected"]:supp=z["enhanced"];audit_seconds=0.
        else:
            t=time.monotonic();supp=enhance();audit_seconds=time.monotonic()-t
        c.need(len(calls)==1 and z["rows"]==policy.semantic(compare({**raw,**supp},lo,hi,selected=z["selected"])["rows"]),"R4 conditional audit parity")
        gap=dict(selected=z["selected"],candidate_frames=z["candidate_frames"],raw_gap_frames=z["raw_gap_frames"],rows=z["rows"],conditional_hpss_calls=int(z["selected"]),audit_only_hpss_calls=int(not z["selected"]),conditional_seconds=elapsed,audit_only_seconds=audit_seconds)
    else:supp=enhance()
    choice=rhythm.choose(dict(sample_rate_hz=RATE,frame_count=len(mono),source_channels=1),beats,peaks)
    eligible=choice["route"]=="BEAT_SYNC_CQT"
    candidates=dict(**raw,adaptive_cqt=rows(harmony.predict_chords(chroma,choice["windows"],hop) if eligible else fixed),**supp)
    for rr in candidates.values():fb.check_rows(rr,lo,hi)
    coverage={v:sum(q["end_frame"]-q["start_frame"] for q in rr if q["label"] is not None)/(hi-lo) for v,rr in candidates.items()}
    comparisons={a+"__"+b:fb.overlap(candidates[a],candidates[b],lo,hi) for a,b in PAIRS}
    t=time.monotonic()
    structures={}
    for name,feat in (("raw_cqt",chroma),("raw_stft",alt),("hpss_cqt",hc),("hpss_stft",hs)):
        z=recurrence.observe(feat,RATE,512,len(mono))
        for q in z["blocks"]:q["interval"]=[back(a) for a in q["interval"]]
        for q in z["boundaries"]:q["frame"]=back(q["frame"])
        for q in z["repetition_pairs"]:q["a"]=[back(a) for a in q["a"]];q["b"]=[back(a) for a in q["b"]]
        structures[name]=z
    structure_sec=time.monotonic()-t
    if k==0:
        z=dict(structures["raw_cqt"]);z["analysis_block_frames"]=z.pop("block_frames");z["analysis_rate_hz"]=RATE
        c.need(z==old["structure"],"B3 exact structure baseline")
    result=dict(ordinal=n,section=k,source_sha256=r["source_sha256"],clock=r["clock"],interval=[lo,hi],original_seal_sha256=r["seal"]["seal_sha256"],original_mix_terminal_sha256=r["terminal_sha256"][1],baseline_exact=k==0,feature_sha256={name:i.digest(np.ascontiguousarray(feat).tobytes()) for name,feat in (("raw_cqt",chroma),("raw_stft",alt),("hpss_cqt",hc),("hpss_stft",hs))},coverage=coverage,candidate_rows=candidates,comparison_native_frames=comparisons,adaptive=dict(eligible=eligible,reason=choice["reason"]),structure_candidates=structures,split=split,seconds=dict(raw_cqt_beat_periodicity=raw_cqt_sec,raw_stft=raw_stft_sec,hpss=split_sec,hpss_cqt=hc_sec,hpss_stft=hs_sec,recurrence_all=structure_sec),native_decodes=0,resample_calls=0,independent_accuracy="NOT_ASSESSED",acceptedClaims=0)
    if conditional_audit:
        result.update(conditional_gap=gap,rhythm=dict(beats=sorted(set(back(v) for v in beats if back(v)<hi)),periodicity=peaks,truth="NOT_ASSESSED"))
    return result

def run(w,d,pin,head,start):
    batch=e.load_pinned(d/"batch-result.json",pin);partial=start==45 and len(batch["rows"])==2
    c.need(len(batch["rows"])==(2 if partial else 4),"B3 native wave")
    ords=[45,48] if partial else list(range(start,start+4))
    target=d/"candidate-tools";target.mkdir(mode=0o700);rows=[]
    for n,k in tasks(start,partial):
        o=run_json([sys.executable,str(P(__file__).resolve()),"worker",str(w),str(d),pin,str(n),str(k),str(start)],cwd=P(__file__).resolve().parents[3],env=dict(os.environ,CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1"),limits=Limits(80,4*1024**3,262144,262144))
        i.write_private(target/("attempt-%02d-%d.json"%(n,k)),o);c.need(o["status"]=="DONE","B3 actual candidate worker")
        z=o["payload"];c.need(z["ordinal"]==n and z["section"]==k and z["source_sha256"]==batch["rows"][ords.index(n)]["source_sha256"] and z["baseline_exact"]==(k==0) and z["native_decodes"]==z["resample_calls"]==z["acceptedClaims"]==0,"B3 candidate lineage")
        rows.append(dict(result=z,observed={q:o[q] for q in ("wall_seconds","wait4_peak_rss_bytes","stdout_bytes_observed","stderr_bytes_observed")}))
        print("BATCH3_TOOL_DONE",n,k,json.dumps(z["coverage"],sort_keys=True),flush=True)
    obj=dict(format="audio-kg-r82-batch3-candidate/1",head=head,batch_sha256=pin,rows=rows,acceptedClaims=0,independent_accuracy="NOT_ASSESSED")
    return dict(result_sha256=i.write_private(target/"result.private.json",obj),calls=len(rows),rows=[dict(ordinal=z["result"]["ordinal"],section=z["result"]["section"],coverage=z["result"]["coverage"],adaptive=z["result"]["adaptive"],structure_counts={v:dict(boundaries=len(q["boundaries"]),repetition_pairs=len(q["repetition_pairs"])) for v,q in z["result"]["structure_candidates"].items()},wall_seconds=z["observed"]["wall_seconds"],peak_rss=z["observed"]["wait4_peak_rss_bytes"]) for z in rows])
class Tests(unittest.TestCase):
    def test_scope(self):
        for start in STARTS:self.assertEqual(len(tasks(start)),6)
        self.assertEqual(tasks(45,True),[(45,0),(48,0),(45,1),(45,2)])
        with self.assertRaises(ValueError):tasks(61)
    def test_geometry(self):
        import p09_native_batch_control as b
        for n,R,C in ((41,22050,2),(42,44100,2),(51,44100,1),(53,48000,2),(55,48000,2)):
            clock=dict(sample_rate_hz=R,frame_count=R*200,source_channels=C);a=dict(format="audio-kg-r82-development-wave/1",clock=clock,ordinal=n,acceptedClaims=0)
            b.batch_clock_gate(clock,geometry_profile="R82_DEV_41_60",authority=a)
            with self.assertRaises(ValueError):b.batch_clock_gate(clock,geometry_profile="R82_DEV_41_60",authority=dict(a,ordinal=61))
        clock=dict(sample_rate_hz=22050,frame_count=22050*200,source_channels=2)
        with self.assertRaises(ValueError):b.batch_clock_gate(clock,geometry_profile="R82_DEV_41_60",authority=dict(format="audio-kg-r82-development-wave/1",clock=clock,ordinal=42,acceptedClaims=0))
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:print(json.dumps(observe(P(sys.argv[2]),P(sys.argv[3]),sys.argv[4],int(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7])),allow_nan=False,sort_keys=True))
