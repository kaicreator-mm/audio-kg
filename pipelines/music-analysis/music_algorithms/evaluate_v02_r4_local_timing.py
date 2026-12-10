"""Fixed private DEV timing witness, original sources only."""
import json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_local_timing import edit_local_timing
from .evaluate_v02_r4_note_center_correction import normalized
from .evaluate_v02_r4_local_pitch_edit import pitch,sha
from .vocal_swift_f0 import SwiftPitch
from .evaluate_v02_r31_pitch_render import PIN

def select(p,n):
    for i in range(0,len(p)-64):
        q=p[i:i+65]
        if np.any(q[:,1]<80) or np.any(q[:,1]>600) or np.max(np.diff(q[:,0]))>400:continue
        a=int(q[0,0]*3);b=int(q[-1,0]*3)
        if a>=0 and b<=n and 24000<=b-a<=144000 and (b-a)//2-1920>=9600:return a,b
    return None
def rms(x,t):
    k=int(round(t));z=x[k-480:k+480].astype(float)
    if len(z)!=960:raise ValueError("RMS support")
    return float(np.log(max(np.sqrt(np.mean(z*z)),1e-6)))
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
            x=normalized(f);p=pitch(x,model);region=select(p,len(x));row={"ordinal":i,"source_sha256":r["audio_sha256"]}
            if region is None:rows.append(dict(row,state="ABSTAIN_NO_VOICED_SUPPORT"));continue
            a,b=region;s=(a+b)//2;d=s+1920
            ticks=np.array([t for t,h in p if a+4800<=t*3<b-4800 and h>0])
            if len(ticks)<12:rows.append(dict(row,state="ABSTAIN_REFERENCE_SUPPORT"));continue
            mapped=np.interp(ticks*3,[a,d,b],[a,s,b]);ref_hz=np.interp(mapped/3,p[:,0],p[:,1])
            if np.any(ref_hz<=0):rows.append(dict(row,state="ABSTAIN_REFERENCE_UNVOICED"));continue
            expected=np.array([rms(x,t) for t in mapped]);prior=np.array([rms(x,t*3) for t in ticks])
            e0=float(np.mean(abs(prior-expected)))
            try:y,q=edit_local_timing(x,s,d,a,b,explicit_dev=True)
            except ValueError as e:rows.append(dict(row,state="ABSTAIN_RENDER",reason=str(e)));continue
            if len(y)!=len(x) or not np.array_equal(y[:a],x[:a]) or not np.array_equal(y[b:],x[b:]) or y[a]!=x[a] or y[b-1]!=x[b-1]:raise RuntimeError("geometry")
            yy=dict(pitch(y,model));common=[j for j,t in enumerate(ticks) if yy.get(t,0)>0]
            e1=float(np.mean(abs(np.array([rms(y,t*3) for t in ticks])-expected)))
            pe=float(np.median(abs(1200*np.log2(np.array([yy[ticks[j]] for j in common])/ref_hz[common])))) if common else None
            path=out/f"{i:03d}-timing.wav";wavfile.write(path,48000,y)
            rate,check=wavfile.read(path)
            if rate!=48000 or not np.array_equal(check,y):raise ValueError("WAV readback")
            rows.append(dict(row,state="RENDERED_DEV",receipt=q,reference_frames=len(ticks),paired_frames=len(common),log_rms_mae_before=e0,log_rms_mae_after=e1,median_mapped_pitch_error_cents=pe,gate_pass=e0>0 and e1<=.8*e0 and len(common)==len(ticks) and pe is not None and pe<=25,outside_exact=True,wav_sha256=sha(path.read_bytes()),wav_bytes=path.stat().st_size))
        result=dict(format="audio-kg-r4-local-timing-dev/1",scope="EXPLICIT_NOMINAL_ANCHOR_MAP_PRIVATE_DEV_ONLY",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:3]))
