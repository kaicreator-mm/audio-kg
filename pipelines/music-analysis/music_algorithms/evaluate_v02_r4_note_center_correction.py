"""Paired correction of previously rendered local DEV +50c; no new source acquisition."""
import hashlib,json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_note_center_correction import correct_center,track_epochs,plan_center
from .evaluate_v02_r4_local_pitch_edit import pitch,sha
from .vocal_swift_f0 import SwiftPitch
from .evaluate_v02_r31_pitch_render import PIN
RAW="5648cecec59b7bf662e5fe8bf2ff8093458d36e512d30cde89cb63a7d7578f76"
def normalized(path):
    rate,x=wavfile.read(path)
    if rate!=48000 or x.ndim!=1:raise ValueError("PCM")
    if x.dtype.kind=="i":x=(x.astype(np.float64)/2**(x.dtype.itemsize*8-1)).astype("<f4")
    if x.dtype!=np.dtype("<f4") or not np.isfinite(x).all():raise ValueError("PCM")
    return x
def main(root,prior,out):
    raw=(root/"manifest.json").read_bytes(); prev=(prior/"result.json").read_bytes()
    if sha(raw)!=PIN or sha(prev)!=RAW:raise ValueError("input pins")
    records={r["ordinal"]:r for r in json.loads(raw)["rows"]}
    prevrows={r["ordinal"]:r for r in json.loads(prev)["rows"]}
    model=SwiftPitch(); rows=[]; start=time.monotonic()
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r=records[i]; p=prevrows[i]; src=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(src.read_bytes())!=r["audio_sha256"] or p["source_sha256"]!=r["audio_sha256"]:raise ValueError("source pin")
            row={"ordinal":i,"source_sha256":r["audio_sha256"]}
            if p["state"]!="RENDERED_DEV":
                rows.append(dict(row,state="INHERITED_ABSTENTION",prior_state=p["state"]));continue
            f=prior/f"{i:03d}-local-plus50.wav"
            if sha(f.read_bytes())!=p["wav_sha256"]:raise ValueError("prior wav")
            x=normalized(src); z=normalized(f); q=p["receipt"]
            if len(x)!=len(z) or sha(x.tobytes())!=q["input_sha256"] or sha(z.tobytes())!=q["output_sha256"]:raise ValueError("PCM pin")
            a,b=q["start"],q["stop"]
            ref=dict(pitch(x,model)); pp=dict(pitch(z,model)); ticks=[t for t,h in ref.items() if a+4800<=t*3<b-4800 and h>0]
            if len(ticks)<12 or any(pp.get(t,0)<=0 for t in ticks):
                rows.append(dict(row,state="ABSTAIN_COVERAGE",reference_frames=len(ticks)));continue
            target=float(np.exp(np.median(np.log([ref[t] for t in ticks]))))
            observed=np.array([pp[t] for t in ticks])
            plan=plan_center(observed,target)
            lo=a+2400; hi=b-2400
            pr=np.array([(t*3,h) for t,h in pp.items() if lo-1000<=t*3<=hi+1000])
            marks=track_epochs(z,pr,lo,hi)
            if marks is None or plan["state"]!="EXPLICIT_CENTER_CORRECTION_DEV":
                rows.append(dict(row,state="ABSTAIN_PLAN_OR_EPOCH",plan=plan,epoch_supported=marks is not None));continue
            try:y,rec=correct_center(z,marks,observed,target,explicit_dev=True)
            except ValueError as e:
                rows.append(dict(row,state="ABSTAIN_RENDER",reason=str(e),plan=plan));continue
            u,v=rec["render"]["start"],rec["render"]["stop"]
            if not a<=u<v<=b or len(y)!=len(z) or not np.array_equal(z[:u],y[:u]) or not np.array_equal(z[v:],y[v:]):raise RuntimeError("support")
            after=dict(pitch(y,model)); common=[t for t in ticks if after.get(t,0)>0]
            e0=np.array([1200*np.log2(pp[t]/ref[t]) for t in common])
            e1=np.array([1200*np.log2(after[t]/ref[t]) for t in common])
            def metric(e):return {"median_abs_error_cents":float(np.median(abs(e))),"centered_rmse_cents":float(np.sqrt(np.mean((e-np.median(e))**2)))} if len(e) else None
            dest=out/f"{i:03d}-center-correct.wav";wavfile.write(dest,48000,y)
            rate,check=wavfile.read(dest)
            if rate!=48000 or not np.array_equal(check,y):raise ValueError("readback")
            rows.append(dict(row,state="RENDERED_DEV",prior_wav_sha256=p["wav_sha256"],fixed_reference_frames=len(ticks),paired_frames=len(common),before=metric(e0),after=metric(e1),recipe=rec,marks=marks.tolist(),prior_support=[a,b],outside_exact=True,wav_sha256=sha(dest.read_bytes()),wav_bytes=dest.stat().st_size))
        result=dict(format="audio-kg-r4-center-correction-dev/1",scope="KNOWN_LOCAL_INJECTION_REFERENCE_CENTER_DEV_ONLY",rows=rows,wall_seconds=time.monotonic()-start,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:4]))
