"""Fixed D02 combined known-degradation DEV, source-local only."""
import json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_dev_composition import execute,digest,RECIPE,REFLECTIONS,fixed_runs
from .vocal_production_dsp import CEILING
from .evaluate_v02_r4_vocal_production import stats,spectrum_distance
from .evaluate_v02_r4_note_center_correction import normalized
from .evaluate_v02_r4_local_pitch_edit import pitch,sha
from .vocal_swift_f0 import SwiftPitch
from .evaluate_v02_r31_pitch_render import PIN
def save(path,x):
    wavfile.write(path,48000,x);rate,y=wavfile.read(path)
    if rate!=48000 or not np.array_equal(x,y):raise ValueError("readback")
    return dict(sha256=sha(path.read_bytes()),bytes=path.stat().st_size,pcm_sha256=digest(x))
def main(root,out):
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=PIN:raise ValueError("manifest pin")
    records={r["ordinal"]:r for r in json.loads(raw)["rows"]};model=SwiftPitch();rows=[];begin=time.monotonic()
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r=records[i];f=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(f.read_bytes())!=r["audio_sha256"]:raise ValueError("source pin")
            x=normalized(f);z=x.astype(float).copy()
            for d,g in REFLECTIONS:z[d:]+=g*x[:-d].astype(float)
            z=z.astype("<f4");runs=fixed_runs(len(z))
            for a,b in runs:z[a:b]=np.where(z[a:b]>=0,-.7,.7)
            row=dict(ordinal=i,source_sha256=r["audio_sha256"],reference_pcm_sha256=digest(x),frames=len(x),reflections=REFLECTIONS,click_runs=runs)
            y,p,q=execute(z,expected_input_sha256=digest(z),recipe=RECIPE,click_runs=runs,explicit_dev=True)
            if q["state"]!="RENDERED_DEV_CANDIDATE":rows.append(dict(row,state=q["state"],receipt=q));continue
            e=lambda v:float(np.mean((v.astype(float)-x.astype(float))**2))
            e0,e1,e2=e(z),e(p),e(y);gain=float(10*np.log10(e0/max(e1,1e-30)))
            ref={t:h for t,h in pitch(x,model) if h>0 and 1600<=t<len(x)/3-1600};yp=dict(pitch(y,model))
            common=[t for t in ref if yp.get(t,0)>0];coverage=len(common)/len(ref) if ref else 0.
            pe=float(np.median(abs(1200*np.log2(np.array([yp[t]/ref[t] for t in common]))))) if common else None
            before=stats(x);after=stats(y);gate=gain>=20 and coverage>=.95 and pe is not None and pe<=15 and after["peak"]<=CEILING
            rows.append(dict(row,state=q["state"],receipt=q,mse_degraded=e0,mse_repair_prefix=e1,mse_final_descriptive=e2,repair_improvement_db=gain,reference_voiced=len(ref),paired_voiced=len(common),coverage=coverage,median_pitch_difference_cents=pe,before=before,after=after,level_normalized_median_spectral_delta_db=spectrum_distance(x,y),gate_pass=bool(gate),damaged=save(out/f"{i:03d}-damaged.wav",z),repair_prefix=save(out/f"{i:03d}-repair-prefix.wav",p),final=save(out/f"{i:03d}-final.wav",y)))
        result=dict(format="audio-kg-r4-composition-dev/1",scope="FIXED_EXPLICIT_C02_C03_C01_KNOWN_COMPOSITE_DEV_ONLY",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:3]))
