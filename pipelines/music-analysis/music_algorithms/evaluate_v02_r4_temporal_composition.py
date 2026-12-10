"""Read retained B01/B02 artifacts; one new B03 candidate only if upstream gate permits."""
import json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_temporal_composition import execute_timing,mapped_positions,digest
from .evaluate_v02_r4_local_timing import rms
from .evaluate_v02_r4_note_center_correction import normalized
from .evaluate_v02_r4_local_pitch_edit import pitch,sha
from .vocal_swift_f0 import SwiftPitch
from .evaluate_v02_r31_pitch_render import PIN
CENTER="059a1c80a25348fafd5adbdf094ef1cbff4b10f6636ae6e65ba182f9c31ba8cb"
ENV="fef84599e1fdf5faaef8b6a71c6d3d5f8068debd134e5d78e509ab8f001bc6df"
def read(p,h):
    b=p.read_bytes()
    if sha(b)!=h:raise ValueError("receipt pin")
    return json.loads(b)
def wav(p,h,ph,bytes_):
    b=p.read_bytes()
    if len(b)!=bytes_ or sha(b)!=h:raise ValueError("file pin")
    x=normalized(p)
    if digest(x)!=ph:raise ValueError("PCM pin")
    return x
def main(root,center,env,out):
    records={r["ordinal"]:r for r in read(root/"manifest.json",PIN)["rows"]}
    cs={r["ordinal"]:r for r in read(center/"result.json",CENTER)["rows"]}
    es={r["ordinal"]:r for r in read(env/"result.json",ENV)["rows"]}
    model=SwiftPitch();rows=[];begin=time.monotonic();out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r,c,e=records[i],cs[i],es[i];f=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(f.read_bytes())!=r["audio_sha256"] or c["source_sha256"]!=r["audio_sha256"] or e["source_sha256"]!=r["audio_sha256"]:raise ValueError("source pin")
            row=dict(ordinal=i,source_sha256=r["audio_sha256"])
            if c["state"]!="RENDERED_DEV":
                rows.append(dict(row,state="INHERITED_ABSTENTION",reason=c["state"]));continue
            en=e["envelope"];q=en["receipt"];cm=c["recipe"]["render"];m=en["metric"]
            if q["input_sha256"]!=cm["output_sha256"]:raise ValueError("parent lineage")
            x=normalized(f)
            old=wav(center/f"{i:03d}-center-correct.wav",c["wav_sha256"],cm["output_sha256"],c["wav_bytes"])
            z=wav(env/f"{i:03d}-envelope.wav",en["wav_sha256"],q["output_sha256"],en["wav_bytes"])
            if len(x)!=len(old) or len(x)!=len(z) or digest(x)!=q["reference_sha256"]:raise ValueError("geometry/ref")
            eligible=en["gate_pass"] and m["coverage"]==m["fixed"]==41 and m["median_abs_error_cents"]<=12 and m["centered_rmse_cents"]<=e["input_metric"]["centered_rmse_cents"]+.5
            admission=dict(envelope_gate=en["gate_pass"],fixed=m["fixed"],coverage=m["coverage"],center=m["median_abs_error_cents"],contour=m["centered_rmse_cents"],contour_limit=e["input_metric"]["centered_rmse_cents"]+.5,eligible=bool(eligible))
            row.update(admission=admission,center_wav_sha256=c["wav_sha256"],envelope_wav_sha256=en["wav_sha256"],reference_pcm_sha256=digest(x))
            if not eligible:
                rows.append(dict(row,state="BLOCKED_UPSTREAM_CONTOUR"));continue
            a,b=q["start"],q["stop"];p=pitch(z,model);rp=pitch(x,model)
            support=p[(p[:,0]*3>=a)&(p[:,0]*3<b)]
            if len(support)<30 or np.any((support[:,1]<80)|(support[:,1]>600)) or np.max(np.diff(support[:,0]))>400:
                rows.append(dict(row,state="ABSTAIN_FRESH_VOICED_SUPPORT"));continue
            ticks=np.array([t for t,h in p if a+4800<=t*3<b-4800 and h>0])
            if len(ticks)<12:rows.append(dict(row,state="ABSTAIN_REFERENCE_SUPPORT"));continue
            y,rec=execute_timing(z,x,expected_input_sha256=q["output_sha256"],expected_reference_sha256=q["reference_sha256"],parent_receipt=q,explicit_dev=True)
            if rec["state"]!="RENDERED_DEV_CANDIDATE":rows.append(dict(row,state=rec["state"],receipt=rec));continue
            bind=dict(output_sha256=digest(y),reference_sha256=digest(x),time_map_sha256=rec["time_map_sha256"])
            mapped=mapped_positions(ticks*3,rec,**bind)
            z_hz=np.interp(mapped/3,p[:,0],p[:,1]);x_hz=np.interp(mapped/3,rp[:,0],rp[:,1])
            if np.any(z_hz<=0):raise ValueError("mapped support")
            expected=np.array([rms(z,t) for t in mapped]);prior=np.array([rms(z,t*3) for t in ticks]);after=np.array([rms(y,t*3) for t in ticks])
            e0=float(np.mean(abs(prior-expected)));e1=float(np.mean(abs(after-expected)))
            yp=dict(pitch(y,model));common=[j for j,t in enumerate(ticks) if yp.get(t,0)>0]
            values=np.array([yp[ticks[j]] for j in common])
            pe=float(np.median(abs(1200*np.log2(values/z_hz[common])))) if common else None
            desc=None
            if common and np.all(x_hz[common]>0):
                er=1200*np.log2(values/x_hz[common]);desc=dict(median_abs_cents=float(np.median(abs(er))),centered_rmse_cents=float(np.sqrt(np.mean((er-np.median(er))**2))))
            path=out/f"{i:03d}-temporal.wav";wavfile.write(path,48000,y);rate,check=wavfile.read(path)
            if rate!=48000 or not np.array_equal(check,y):raise ValueError("readback")
            rows.append(dict(row,state=rec["state"],receipt=rec,fixed_ticks=[int(t) for t in ticks],fixed_frames=len(ticks),paired_frames=len(common),log_rms_mae_before=e0,log_rms_mae_after=e1,median_mapped_pitch_error_cents=pe,original_mapped_pitch_descriptive=desc,gate_pass=bool(e0>0 and e1<=.8*e0 and len(common)==len(ticks) and pe is not None and pe<=25),wav_sha256=sha(path.read_bytes()),wav_bytes=path.stat().st_size))
        result=dict(format="audio-kg-r4-temporal-composition-dev/1",scope="RETAINED_B01_B02_TO_B03_PRIVATE_DEV_ONLY",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:5]))
