"""Known-injection C03 paired private DEV; separation-only comparison not assessed."""
import json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_dry_stem_restore import cancel_reflections,cancel_leakage
from .evaluate_v02_r4_note_center_correction import normalized
from .evaluate_v02_r4_local_pitch_edit import sha
from .evaluate_v02_r31_pitch_render import PIN
from .separation import si_sdr
REFLECTIONS=[[960,.25],[2400,-.12]]
CAL=4800
def mse(x,y):
    d=x.astype(float)-y.astype(float);return float(np.mean(d*d))
def save(path,x):
    wavfile.write(path,48000,x);rate,y=wavfile.read(path)
    if rate!=48000 or not np.array_equal(x,y):raise ValueError("WAV readback")
    return dict(sha256=sha(path.read_bytes()),bytes=path.stat().st_size,pcm_sha256=sha(x.tobytes()))
def leakage(n):
    t=np.arange(n,dtype=float)/48000
    return ((.7+.3*np.sin(2*np.pi*2.3*t))*(.12*np.sin(2*np.pi*317*t)+.08*np.sin(2*np.pi*911*t)+.06*np.cos(2*np.pi*1511*t))).astype("<f4")
def main(root,out):
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=PIN:raise ValueError("manifest pin")
    records={r["ordinal"]:r for r in json.loads(raw)["rows"]}
    rows=[];begin=time.monotonic();out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r=records[i];f=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(f.read_bytes())!=r["audio_sha256"]:raise ValueError("source pin")
            x=normalized(f);row=dict(ordinal=i,source_sha256=r["audio_sha256"],reference_pcm_sha256=sha(x.tobytes()),source_frames=len(x),routes={})
            for route in ("reflection","leakage"):
                if route=="reflection":
                    ref=x;z=x.astype(float).copy()
                    for d,g in REFLECTIONS:z[d:]+=g*x[:-d].astype(float)
                    z=z.astype("<f4");support=[0,len(x)];recipe=dict(reflections=REFLECTIONS,history="ZERO_INITIAL_HISTORY",tail="TRUNCATED_TO_INPUT")
                    repair=lambda:cancel_reflections(z,REFLECTIONS,explicit_dev=True)
                else:
                    ref=np.r_[np.zeros(CAL,dtype="<f4"),x];r=leakage(len(ref))
                    z=(ref.astype(float)+.35*r.astype(float)).astype("<f4");support=[CAL,len(ref)]
                    recipe=dict(coefficient=.35,calibration=[0,CAL],reference_formula="MULTITONE_MODULATED_V1",leakage_reference_sha256=sha(r.tobytes()),source_offset_samples=CAL)
                    repair=lambda:cancel_leakage(z,r,[0,CAL],explicit_dev=True)
                if np.max(abs(z))>1:row["routes"][route]=dict(state="ABSTAIN_INJECTION_PEAK",recipe=recipe);continue
                try:y,q=repair()
                except ValueError as e:row["routes"][route]=dict(state="ABSTAIN_REPAIR",recipe=recipe,reason=str(e));continue
                if len(y)!=len(ref) or not np.isfinite(y).all() or np.max(abs(y))>1:raise ValueError("invariant")
                a,b=support;ref_h=ref[a:b];z_h=z[a:b];y_h=y[a:b]
                e0=mse(ref_h,z_h);e1=mse(ref_h,y_h)
                if e0<=0:raise ValueError("fixture")
                gain=float(10*np.log10(e0/max(e1,1e-30)))
                coef_error=abs(q["coefficient"]-.35) if route=="leakage" else None
                gate=gain>=(20 if route=="reflection" else 15) and (coef_error is None or coef_error<=.02)
                row["routes"][route]=dict(state="RENDERED_DEV",recipe=recipe,receipt=q,evaluation_support=support,mse_before=e0,mse_after=e1,improvement_db=gain,coefficient_error=coef_error,si_sdr_before=si_sdr(ref_h[:,None],z_h[:,None]),si_sdr_after=si_sdr(ref_h[:,None],y_h[:,None]),gate_pass=bool(gate),damaged=save(out/f"{i:03d}-{route}-damaged.wav",z),restored=save(out/f"{i:03d}-{route}-restored.wav",y))
            rows.append(row)
        result=dict(format="audio-kg-r4-dry-restore-dev/1",scope="EXPLICIT_KNOWN_DEGRADATION_PRIVATE_DEV_ONLY",separation_only_comparison="NOT_ASSESSED",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:3]))
