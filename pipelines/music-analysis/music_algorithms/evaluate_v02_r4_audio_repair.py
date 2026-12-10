"""Known-injection repair on existing private original PJS DEV references."""
import json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_audio_repair import reduce_stationary_noise,repair_clipping,repair_clicks
from .evaluate_v02_r4_note_center_correction import normalized
from .evaluate_v02_r4_local_pitch_edit import sha
from .evaluate_v02_r31_pitch_render import PIN

def mse(x,y,mask=None):
    d=x.astype(float)-y.astype(float)
    return float(np.mean(d*d if mask is None else d[mask]**2))
def save(path,x):
    wavfile.write(path,48000,x)
    rate,y=wavfile.read(path)
    if rate!=48000 or not np.array_equal(x,y):raise ValueError("readback")
    return {"sha256":sha(path.read_bytes()),"bytes":path.stat().st_size,"pcm_sha256":sha(x.tobytes())}
def main(root,out):
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=PIN:raise ValueError("manifest pin")
    records={r["ordinal"]:r for r in json.loads(raw)["rows"]}
    rows=[];begin=time.monotonic();out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r=records[i];f=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(f.read_bytes())!=r["audio_sha256"]:raise ValueError("source pin")
            x=normalized(f); row={"ordinal":i,"source_sha256":r["audio_sha256"],"input_frames":len(x),"reference_pcm_sha256":sha(x.tobytes()),"routes":{}}
            for route in ("noise","clip","click"):
                mask=None; recipe={}
                if route=="noise":
                    seed=44000+i; rng=np.random.default_rng(seed)
                    n=rng.standard_normal(len(x)); sd=np.sqrt(np.mean(x.astype(float)**2)/10)
                    n=n*(sd/np.sqrt(np.mean(n*n)))
                    profile=rng.standard_normal(48000);profile=(profile*(sd/np.sqrt(np.mean(profile*profile)))).astype("<f4")
                    z=(x+n).astype("<f4")
                    recipe={"seed":seed,"profile_frames":len(profile),"target_snr_db":10,"profile_pcm_sha256":sha(profile.tobytes())}
                    if np.max(abs(z))>1:row["routes"][route]={"state":"ABSTAIN_INJECTION_PEAK","recipe":recipe};continue
                    repair=lambda:reduce_stationary_noise(z,profile,explicit_dev=True)
                elif route=="clip":
                    th=float(np.float32(np.quantile(abs(x),.99)));z=np.clip(x,-th,th).astype("<f4");mask=abs(z)>=th
                    recipe={"threshold":th,"quantile":.99,"affected_samples":int(mask.sum())}
                    repair=lambda:repair_clipping(z,th,explicit_dev=True)
                else:
                    runs=[[int(k),int(k)+3] for k in np.linspace(48000,len(x)-48000,12,dtype=int)]
                    mask=np.zeros(len(x),dtype=bool);z=x.copy()
                    for a,b in runs:mask[a:b]=True;z[a:b]=np.where(x[a:b]>=0,-.7,.7)
                    recipe={"runs":runs,"replacement_magnitude":.7,"affected_samples":int(mask.sum())}
                    repair=lambda:repair_clicks(z,runs,explicit_dev=True)
                try:y,q=repair()
                except ValueError as e:row["routes"][route]={"state":"ABSTAIN_REPAIR","recipe":recipe,"reason":str(e)};continue
                if len(y)!=len(x) or not np.isfinite(y).all() or np.max(abs(y))>1 or (mask is not None and not np.array_equal(y[~mask],z[~mask])):raise RuntimeError("repair invariant")
                e0=mse(z,x,mask);e1=mse(y,x,mask)
                if e0<=0 or e1<=0:raise ValueError("nonpositive fixture error")
                improvement_db=10*np.log10(e0/e1);fraction=1-e1/e0
                gate=improvement_db>=3 if route=="noise" else fraction>=(.2 if route=="clip" else .8)
                damaged=save(out/f"{i:03d}-{route}-damaged.wav",z);repaired=save(out/f"{i:03d}-{route}-repaired.wav",y)
                row["routes"][route]=dict(state="RENDERED_DEV",recipe=recipe,receipt=q,mse_before=e0,mse_after=e1,improvement_db=float(improvement_db),relative_mse_reduction=float(fraction),gate_pass=bool(gate),untouched_exact=mask is not None,damaged=damaged,repaired=repaired)
            rows.append(row)
        result=dict(format="audio-kg-r4-audio-repair-dev/1",scope="FIXED_KNOWN_INJECTION_PRIVATE_DEV_ONLY",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:3]))
