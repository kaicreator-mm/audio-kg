"""Fixed original PJS DEV, explicit C01 chain and descriptive paired metrics."""
import json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from scipy.signal import welch
from .vocal_production_dsp import render_vocal,CEILING
from .evaluate_v02_r4_note_center_correction import normalized
from .evaluate_v02_r4_local_pitch_edit import pitch,sha
from .vocal_swift_f0 import SwiftPitch
from .evaluate_v02_r31_pitch_render import PIN
RECIPE=["highpass","compressor","deesser","limiter"]

def stats(x):
    v=x.astype(float);peak=float(np.max(abs(v)));rms=float(np.sqrt(np.mean(v*v)))
    f,p=welch(v,fs=48000,nperseg=2048)
    b=(f>=5000)&(f<=9000)
    return {"peak":peak,"rms":rms,"crest_db":float(20*np.log10(max(peak,1e-10)/max(rms,1e-10))),"relative_5_9khz_energy":float(np.sum(p[b])/max(np.sum(p),1e-20))}

def spectrum_distance(x,y):
    # Normalize total spectral energy, so gain alone cannot improve this metric.
    f,p=welch(x.astype(float),fs=48000,nperseg=2048);_,q=welch(y.astype(float),fs=48000,nperseg=2048)
    p=p/max(np.sum(p),1e-20);q=q/max(np.sum(q),1e-20)
    b=(f>=100)&(f<=10000)&(p>1e-7)
    return float(np.median(abs(10*np.log10(np.maximum(q[b],1e-12)/p[b])))) if np.any(b) else None

def main(root,out):
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=PIN:raise ValueError("manifest pin")
    records={r["ordinal"]:r for r in json.loads(raw)["rows"]}
    model=SwiftPitch();rows=[];begin=time.monotonic()
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r=records[i];f=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(f.read_bytes())!=r["audio_sha256"]:raise ValueError("source pin")
            x=normalized(f);p=pitch(x,model)
            ref={t:h for t,h in p if h>0 and 1600<=t<len(x)/3-1600}
            if not ref:rows.append(dict(ordinal=i,state="ABSTAIN_NO_VOICED_REFERENCE"));continue
            y,q=render_vocal(x,RECIPE,explicit_dev=True)
            if len(y)!=len(x):raise RuntimeError("length")
            yp=dict(pitch(y,model));common=[t for t in ref if yp.get(t,0)>0]
            pe=float(np.median(abs(1200*np.log2(np.array([yp[t]/ref[t] for t in common]))))) if common else None
            before=stats(x);after=stats(y);coverage=len(common)/len(ref)
            path=out/f"{i:03d}-production.wav";wavfile.write(path,48000,y)
            rate,check=wavfile.read(path)
            if rate!=48000 or not np.array_equal(check,y):raise RuntimeError("readback")
            rows.append(dict(ordinal=i,state="RENDERED_DEV",source_sha256=r["audio_sha256"],receipt=q,before=before,after=after,level_normalized_median_spectral_delta_db=spectrum_distance(x,y),reference_voiced=len(ref),paired_voiced=len(common),coverage=coverage,median_pitch_difference_cents=pe,gate_pass=coverage>=.95 and pe is not None and pe<=15 and after["peak"]<=CEILING,wav_sha256=sha(path.read_bytes()),wav_bytes=path.stat().st_size))
        result=dict(format="audio-kg-r4-vocal-production-dev/1",scope="FIXED_EXPLICIT_RECIPE_PRIVATE_DEV_ONLY",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:3]))
