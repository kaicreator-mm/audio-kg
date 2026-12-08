"""R7 same full-song retained PCM: historical recurrence and new checkerboard boundary route."""
import time,json,unittest
import numpy as np
import librosa
import sap
import sap_v2_contract as c
import v02_r1_retained as retained
import v02_tool_comparison as stft
import v02_whole_structure as old
import r7_novelty as novelty
from music_algorithms import channel,recurrence,recurrence_temporal
RATE=22050
def match(a,b,rate):
    # Ordered maximum cardinality one-to-one within 3 native seconds.
    i=j=m=0
    while i<len(a) and j<len(b):
        if a[i]<b[j]-3*rate:i+=1
        elif b[j]<a[i]-3*rate:j+=1
        else:m+=1;i+=1;j+=1
    return dict(left=len(a),right=len(b),matched=m,left_only=len(a)-m,right_only=len(b)-m,tolerance_seconds=3,truth="NOT_ASSESSED")
def observe(w,d,b,h,*,loaded=None,feature_observer=None):
    r,_,x,mp=retained.load_member(w,0,d,b,h,whole=True) if loaded is None else loaded
    c.need(r["source_sha256"]==h,"loaded whole source")
    N=r["clock"]["frame_count"];R=r["clock"]["sample_rate_hz"];M=len(x)
    c.need(mp["source_start_frame"]==0 and mp["source_end_frame"]==N and mp["target_start_frame"]==0 and mp["target_end_frame"]==M and mp["target_rate_hz"]==RATE and M==sap.mapped(N,R,RATE),"whole PCM")
    mono,proj=channel.mean_mono(x);c.need(proj["retained_energy_ratio"] is None or proj["retained_energy_ratio"]>=.1,"whole mono cancellation")
    t=time.monotonic();a=np.zeros((12,1+M//512)) if np.sqrt(np.mean(mono*mono))<1e-5 else librosa.feature.chroma_cqt(y=mono,sr=RATE,hop_length=512);s1=time.monotonic()-t
    t=time.monotonic();z=stft.stft_chroma(mono,whole=True);s2=time.monotonic()-t
    t=time.monotonic();ra=recurrence.observe(a,RATE,512,M);rb=recurrence.observe(z,RATE,512,M);s3=time.monotonic()-t
    c.need([q["interval"] for q in ra["blocks"]]==[q["interval"] for q in rb["blocks"]],"matched grid")
    t=time.monotonic();temporal={k:recurrence_temporal.observe(v,RATE,512,M) for k,v in (("raw_cqt",a),("raw_stft",z))};s4=time.monotonic()-t
    # Keep compact full native sequence evidence and exact uncapped pair counters.
    for q in temporal.values():
        for k in ("matched_baseline","temporal"):
            q[k].pop("offset_observations")
            for row in q[k]["sequence_candidates"]:
                for key in ("a","b"):row[key]=[N if j==M else sap.mapped(j,RATE,R) for j in row[key]]
    t=time.monotonic();na=novelty.observe(a,RATE,512,M);nb=novelty.observe(z,RATE,512,M);s5=time.monotonic()-t
    for v in (na,nb):
        for q in v["boundaries"]:q["frame"]=sap.mapped(q["frame"],RATE,R)
    if feature_observer is not None:feature_observer(a,z,M)
    structs={k:old.map_structure(v,N,R,M) for k,v in (("raw_cqt",ra),("raw_stft",rb))}
    novel={"raw_cqt":na,"raw_stft":nb}
    def frames(v):return sorted(q["frame"] for q in v["boundaries"])
    comparisons={k:match(frames(structs[k]),frames(novel[k]),R) for k in structs}
    comparisons["novelty_cqt_stft"]=match(frames(na),frames(nb),R)
    summary=dict(duration_seconds=N/R,recurrence={k:dict(boundaries=len(v["boundaries"]),repetition_pairs=len(v["repetition_pairs"])) for k,v in structs.items()},novelty={k:dict(boundaries=len(v["boundaries"]),evaluated_centers=v["evaluated_centers"],state=v["state"]) for k,v in novel.items()},temporal={k:dict(paired_counts=v["paired_counts"],baseline_sequences=v["matched_baseline"]["sequence_candidates_total"],temporal_sequences=v["temporal"]["sequence_candidates_total"]) for k,v in temporal.items()},comparisons=comparisons)
    return dict(format="audio-kg-r7-whole-pair/1",source_sha256=h,clock=r["clock"],interval=[0,N],resampling_receipt_sha256=mp["resampling_receipt_sha256"],prior_seal_sha256=r["seal"]["seal_sha256"],structures=structs,novelty=novel,temporal=temporal,summary=summary,seconds=dict(cqt=s1,stft=s2,recurrence_both=s3,temporal_both=s4,novelty_both=s5),native_decodes=0,resample_calls=0,acceptedClaims=0,independent_accuracy="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def test_match(self):
        self.assertEqual(match([10,20,50],[12,21,90],1)["matched"],2)
        self.assertEqual(match([],[],1)["matched"],0)
if __name__=="__main__":unittest.main(verbosity=2)
