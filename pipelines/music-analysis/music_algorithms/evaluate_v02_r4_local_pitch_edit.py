"""Private bounded DEV local edit witness. Existing PJS sources only."""
import hashlib,json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_local_pitch_edit import edit_local_pitch
from .vocal_swift_f0 import SwiftPitch
from .resampling import resample_pcm
from .evaluate_v02_r31_pitch_render import PIN

def sha(b):return hashlib.sha256(b).hexdigest()
def pitch(x,model):
    v,_=resample_pcm(x[:,None],48000,16000)
    return np.array(model.infer(v[:,0])["rows"],dtype=float)
def select(x,p):
    # First 0.55s voiced stable window, no selection using output.
    for i in range(0,len(p),5):
        a=p[i:i+55]
        if len(a)<55:break
        if np.any(a[:,1]<100) or np.any(a[:,1]>500) or np.max(a[:,1])/np.min(a[:,1])>1.12:continue
        start=int(a[0,0]*3); end=int(a[-1,0]*3)
        if start<2000 or end+2000>=len(x) or end-start<24000:continue
        period=48000/float(np.median(a[:,1]))
        seed=start+int(np.argmax(x[start:start+int(period)]))
        m=[seed]
        while m[-1]+period*1.2<end:
            pred=m[-1]+period
            lo=int(pred-.15*period); hi=int(pred+.15*period)+1
            nxt=lo+int(np.argmax(x[lo:hi]))
            m.append(nxt)
        if len(m)>=12:
            d=np.diff(m)
            if np.all((d>=80)&(d<=960)) and np.all(np.abs(np.diff(d))<=.25*d[:-1]):
                return np.array(m,dtype=np.int64)
    return None
def main(root,out):
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=PIN:raise ValueError("manifest pin")
    records={r["ordinal"]:r for r in json.loads(raw)["rows"]}
    model=SwiftPitch(); rows=[]; start=time.monotonic()
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r=records[i]; path=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(path.read_bytes())!=r["audio_sha256"]:raise ValueError("dev pin")
            rate,x=wavfile.read(path)
            if rate!=48000 or x.ndim!=1 or x.dtype.kind!="i":raise ValueError("PCM")
            x=(x.astype(np.float64)/2**(x.dtype.itemsize*8-1)).astype("<f4")
            p=pitch(x,model); m=select(x,p)
            row={"ordinal":i,"source_sha256":r["audio_sha256"]}
            if m is None:
                rows.append(dict(row,state="ABSTAIN_NO_STABLE_WINDOW"));continue
            try:y,q=edit_local_pitch(x,m,50,explicit_dev=True)
            except ValueError as e:
                rows.append(dict(row,state="ABSTAIN_RENDER",reason=str(e)));continue
            a,b=q["start"],q["stop"]
            if len(x)!=len(y) or not np.array_equal(x[:a],y[:a]) or not np.array_equal(x[b:],y[b:]):raise RuntimeError("exact support invariant")
            pp=dict(pitch(y,model)); ds=[1200*np.log2(pp[t]/f) for t,f in p if a+2400<=t*3<b-2400 and f>0 and pp.get(t,0)>0]
            denom=sum(a+2400<=t*3<b-2400 and f>0 for t,f in p)
            dest=out/f"{i:03d}-local-plus50.wav";wavfile.write(dest,48000,y)
            rr,yy=wavfile.read(dest)
            if rr!=48000 or not np.array_equal(yy,y):raise ValueError("readback")
            rows.append(dict(row,state="RENDERED_DEV",receipt=q,marks=m.tolist(),outside_bit_exact=True,paired_voiced=len(ds),reference_voiced=int(denom),median_shift_cents=float(np.median(ds)) if ds else None,median_abs_target_error_cents=float(np.median(np.abs(np.array(ds)-50))) if ds else None,wav_sha256=sha(dest.read_bytes()),wav_bytes=dest.stat().st_size))
        result=dict(format="audio-kg-r4-local-pitch-dev/1",scope="EXPLICIT_LOCAL_PLUS50_DEV_NOT_NATURAL_CORRECTION",rows=rows,wall_seconds=time.monotonic()-start,gpu=False,provider_calls=0,training=False,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b)
        print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
