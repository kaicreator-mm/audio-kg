"""Bounded original GuitarSet reference evaluation; no model tuning.

Fixed first 12 s of three original microphone recordings. Score pYIN only
at annotation-matched single-string voiced centers. Beat grid reference is
not independent human performance onset truth. No singer qualification.
"""
import hashlib, json, math, sys, wave, time
from pathlib import Path
import numpy as np
from music_algorithms import resampling, vocal_frames, vocal_contour, features, periodicity, rhythm

IDS=("03_BN3-119-G_solo","00_BN1-129-Eb_solo","01_BN1-129-Eb_solo")
SECONDS=12
PINS={
"03_BN3-119-G_solo.jams":"f91f1a7911cbacd32927588060ddbcbed2a25dec1abd09b5e872bef79c3234e4",
"00_BN1-129-Eb_solo.jams":"2258ef6f5dc58437f2807dfc0c05416ad8498cd345f95d6563b13d19283e6d54",
"01_BN1-129-Eb_solo.jams":"ecdd877eaf6208cfefa47b74c1a6a5211146e12dfa0f5132345a4c456cd67fc8",
"03_BN3-119-G_solo_mic.wav":"363ecc7d9a3817fb48e20a81889021734f6c1070a106131a8c132868a37be057",
"00_BN1-129-Eb_solo_mic.wav":"2a6057d0485d8ee2f4a04175ee085d610c0f7a13194e083b13ce803bec091d43",
"01_BN1-129-Eb_solo_mic.wav":"76330537c6a88df56c7e338da9dd81d84cbf7f3a5ae7cd1b32a663bded6b76b4"}
def verify(p):
    if hashlib.sha256(p.read_bytes()).hexdigest()!=PINS[p.name]:raise ValueError("source pin")
    return p

def match_beats(pred,ref,tol=.07):
    edges=sorted((abs(a-b),i,j) for i,a in enumerate(pred) for j,b in enumerate(ref) if abs(a-b)<=tol)
    used_p=set();used_r=set()
    for _,i,j in edges:
        if i not in used_p and j not in used_r:used_p.add(i);used_r.add(j)
    return dict(predicted=len(pred),reference=len(ref),matched=len(used_p),tolerance_seconds=tol)

def evaluate(root,id):
    t0=time.monotonic()
    j=json.loads(verify(root/(id+".jams")).read_text())
    with wave.open(str(verify(root/(id+"_mic.wav"))),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,44100) or w.getnframes()<SECONDS*44100:raise ValueError("audio geometry")
        duration=w.getnframes()/44100
        q=np.frombuffer(w.readframes(SECONDS*44100),dtype="<i2")
    if abs(duration-j["file_metadata"]["duration"])>.05:raise ValueError("duration mismatch")
    x=q.astype("<f4")[:,None]/32768
    rms=float(np.sqrt(np.mean(x.astype("float64")**2)))
    if rms<=1/32768 or len(np.unique(q))<256:raise ValueError("non-musical fixture")
    annotations=j["annotations"];tracks=[]
    for a in annotations:
        if a["namespace"]!="pitch_contour":continue
        d=a["data"]
        if isinstance(d,dict):pairs=zip(d["time"],d["value"])
        else:pairs=((z["time"],z["value"]) for z in d)
        v=[(float(t),float(z["frequency"])) for t,z in pairs if z["voiced"] and z["frequency"]>0]
        if v:
            times,freq=np.array(v).T
            if not np.all(np.diff(times)>0):raise ValueError("reference times")
            tracks.append((times,freq))
    if not tracks:raise ValueError("missing pitch reference")
    pcm,_=resampling.resample_pcm(x,44100,16000)
    rows,_,pv,dv=vocal_frames.observe(pcm,16000,minimum_rms=1/32768)
    notes=vocal_contour.summarize(rows)["notes"]
    observed=[]
    def refs(t):
        out=[]
        for ts,hz in tracks:
            k=int(np.argmin(abs(ts-t)))
            if abs(ts[k]-t)<=.010:out.append(float(hz[k]))
        return out
    counts={"single":0,"multi":0,"unannotated":0,"matched":0,"missed":0,"within_50":0,"outside_candidate":0}
    errors=[]
    for row in rows:
        for fr in row["frames"]:
            t=(fr["start_frame"]+fr["end_frame"])/32000
            f=refs(t);hz=fr["f0_hz"]
            if len(f)!=1:
                counts["multi" if f else "unannotated"]+=1
                counts["outside_candidate"]+=int(hz is not None)
                continue
            counts["single"]+=1
            e=None
            if hz is None:counts["missed"]+=1
            else:
                counts["matched"]+=1;e=abs(1200*math.log2(hz/f[0]));errors.append(e);counts["within_50"]+=int(e<=50)
            observed.append({"time":t,"ref_hz":f[0],"candidate_hz":hz,"abs_error_cents":e})
    note_score={"single_reference_center":0,"correct_midi":0,"unscored":0}
    for n in notes:
        t=sum(n["interval"])/32000
        f=refs(t)
        if len(f)==1:
            note_score["single_reference_center"]+=1
            note_score["correct_midi"]+=int(n["midi"]==round(69+12*math.log2(f[0]/440)))
        else:note_score["unscored"]+=1
    y,_=resampling.resample_pcm(x,44100,22050)
    c,b,h=features.observe(y[:,0],22050)
    p=periodicity.candidates(x,44100)
    ref_beats=sorted({float(z["time"]) for a in annotations if a["namespace"]=="beat_position" for z in a["data"] if 0<=z["time"]<SECONDS})
    tempo=[float(z["value"]) for a in annotations if a["namespace"]=="tempo" for z in a["data"] if z["time"]<=0]
    rr=rhythm.choose(dict(sample_rate_hz=22050,frame_count=len(y)),b,p)
    return dict(id=id,source_duration=duration,interval_seconds=[0,SECONDS],pcm_rms=rms,pcm_peak=float(np.max(np.abs(x))),pcm_unique=len(np.unique(q)),pitch=counts,median_absolute_cents=float(np.median(errors)) if errors else None,note_count=len(notes),note_center_score=note_score,beat_grid=match_beats([v/22050 for v in b],ref_beats),tempo_reference=tempo,periodicity=p,routing=rr["reason"],voiced_windows=int(pv.sum()),descriptor_windows=int(dv.sum()),wall_seconds=time.monotonic()-t0,frame_observations=observed,acceptedClaims=0)
if __name__=="__main__":
    root=Path(sys.argv[1])
    rows=[]
    for id in IDS:
        z=evaluate(root,id);rows.append(z)
        print(json.dumps({k:v for k,v in z.items() if k!="frame_observations"},allow_nan=False),flush=True)
    (root/"original_result.json").write_text(json.dumps(dict(format="guitarset-scoped-reference/1",rows=rows,acceptedClaims=0),allow_nan=False,sort_keys=True))
