"""Independent accompaniment pitch-class candidates, not harmonic truth."""
import math
from collections import Counter
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal
import scipy
import sap
NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
LABELS=[f"{NAMES[r]}:{q}" for r in range(12) for q in ("maj","min")]
T=np.zeros((24,12))
for r in range(12):
    for i,third in enumerate((4,3)):
        T[2*r+i,[r,(r+third)%12,(r+7)%12]]=1/math.sqrt(3)
def chroma(samples,rate,low,high):
    """Average peak magnitude across channels and local 0.5s windows."""
    n=max(1,round(.5*rate));hop=max(1,n//2);fft=1<<(2*n-1).bit_length()
    if len(samples)<n//2 or np.sqrt(np.mean(np.square(samples,dtype=np.float64)))<1e-5:
        return np.zeros(12)
    win=np.hanning(n);out=np.zeros(12)
    for a in range(0,max(1,len(samples)-n+1),hop):
        x=samples[a:a+n]
        if len(x)<n:x=np.pad(x,((0,n-len(x)),(0,0)))
        mag=np.mean(np.abs(np.fft.rfft(x*win[:,None],n=fft,axis=0)),axis=1)
        k,_=signal.find_peaks(mag)
        k=k[(k*rate/fft>=low)&(k*rate/fft<=high)]
        if len(k)==0:continue
        k=k[mag[k]>=.07*mag[k].max()]
        for j in k:
            a0,b,c=np.log(np.maximum(mag[j-1:j+2],1e-12))
            shift=np.clip(.5*(a0-c)/(a0-2*b+c) if a0-2*b+c else 0.,-.5,.5)
            hz=(j+shift)*rate/fft
            midi=69+12*math.log2(hz/440.)
            if abs(midi-round(midi))<=.35:
                out[round(midi)%12]+=mag[j]
    return out/max(float(out.sum()),1e-12)
def estimate(other,other_rate,bass,bass_rate):
    a=chroma(other,other_rate,110,2000)
    b=chroma(bass,bass_rate,45,500)
    score=T@a/max(float(np.linalg.norm(a)),1e-12)
    best,second=np.argsort(-score,kind="stable")[:2]
    margin=float(score[best]-score[second])
    # Don't force a triad on one/two pitches, silence or a weak template.
    active=int(np.sum(a>=max(.07,.15*float(a.max()))))
    label=LABELS[best] if active>=3 and score[best]>=.7 and margin>=.035 else None
    bass_pc=NAMES[int(np.argmax(b))] if b.max()>=.35 else None
    return {"label":label,"similarity":float(score[best]),"margin":margin,
            "active_pitch_classes":active,"bass_pitch_class_candidate":bass_pc}
def measure(root,artifacts,N,R,native_chords=()):
    selected={a["id"]:a for a in artifacts if a["id"] in ("bass","other") and a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL"}
    if set(selected)!={"bass","other"}:return None
    recipe={"format":"sap-accompaniment-harmony/1","numpy":np.__version__,"scipy":scipy.__version__,"soundfile":sf.__version__,
        "method":"2s source windows; channel magnitude average, 0.5s Hann frames, half overlap, 2x-or-more FFT padding, interpolated peaks >=7% of max in range; pitch quantization <=35 cents; other 110-2000Hz triad cosine >=.7 margin >=.035 and >=3 active pitch classes; bass 45-500Hz separately reported if dominant >=.35",
        "limitations":"12-TET major/minor only, estimated stems; no verified chord, key, inversion, meter or tuning; overlapping native candidates compared by interval, no forced winner"}
    from contextlib import ExitStack
    rows=[]
    with ExitStack() as stack:
        fs={}
        for k,a in selected.items():
            p=sap.safe(Path(root),a["path"]);w=a["waveform"]
            sap.need(sap.file_sha(p)==a["sha256"],"harmony stem drift")
            f=stack.enter_context(sf.SoundFile(str(p)))
            sap.need((f.frames,f.samplerate,f.channels)==(w["frame_count"],w["sample_rate_hz"],w["channels"]) and f.frames==sap.mapped(N,R,f.samplerate),"harmony geometry")
            fs[k]=f
        for lo in range(0,N,2*R):
            hi=min(N,lo+2*R);x={}
            for k,f in fs.items():
                a,b=sap.map_interval(lo,hi,N,R,f.samplerate,f.frames);f.seek(a)
                v=f.read(b-a,dtype="float32",always_2d=True)
                sap.need(len(v)==b-a and np.isfinite(v).all(),"harmony samples");x[k]=v
            z=estimate(x["other"],fs["other"].samplerate,x["bass"],fs["bass"].samplerate)
            spans=[(max(0,min(hi,c["end_frame"])-max(lo,c["start_frame"])),c) for c in native_chords if c["end_frame"] is not None and c["state"]=="CANDIDATE" and c["value"]["label"] is not None]
            overlap,c=max(spans,key=lambda v:v[0],default=(0,None))
            native=c["value"]["label"] if overlap>=(hi-lo)/2 else None
            relation=("AGREE" if native==z["label"] else "CONFLICT") if native and z["label"] else "ACCOMPANIMENT_ONLY" if z["label"] else "NATIVE_ONLY" if native else "BOTH_ABSTAIN"
            rows.append({"start_frame":lo,"end_frame":hi,**z,"native_label":native,"native_record_id":c["id"] if native else None,"relation":relation})
    counts=Counter(z["relation"] for z in rows);frames=Counter()
    for z in rows:frames[z["relation"]]+=z["end_frame"]-z["start_frame"]
    return {"format":"sap-accompaniment-harmony/1","recipe":recipe,"recipe_sha256":sap.digest(sap.canonical(recipe)),"source_frame_count":N,"sample_rate_hz":R,
            "stem_pins":{k:a["sha256"] for k,a in sorted(selected.items())},"summary":{"window_count":len(rows),"relation_counts":dict(sorted(counts.items())),"relation_frames":dict(sorted(frames.items())),"candidate_label_counts":dict(sorted(Counter(z["label"] for z in rows if z["label"]).items()))},"windows":rows,"acceptedClaims":0}
