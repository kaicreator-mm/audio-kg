"""Real private pitch render pilot on fixed retained PJS dev, no training."""
import hashlib,json,pathlib,sys,time,shutil
import numpy as np
from scipy.io import wavfile
from .vocal_pitch_render import render
from .vocal_swift_f0 import SwiftPitch,MODEL_SHA256
from .resampling import resample_pcm
from .vocal_source_filter import describe
PIN="c9ce3ea81d82bef0f7cc81154b4f10d3c37877a0d39239f649a815478eee344f"
def sha(b):return hashlib.sha256(b).hexdigest()
def prep(x,model):
    y,recipe=resample_pcm(x[:,None],48000,16000);y=y[:,0]
    scale=max(1.,float(np.max(abs(y))));p=model.infer(y/scale)
    return y,dict(p["rows"]),scale
def compare(original,y,ref,p,expected_cents):
    end=min(len(original),len(y))-4000
    planned=[k for k,h in ref.items() if h>0 and 4000<=k<end]
    matched=[k for k in planned if p.get(k,0)>0]
    d=np.array([1200*np.log2(p[k]/ref[k])-expected_cents for k in matched])
    envelopes=[]
    for k in range(8000,end-1024,16000):
        a,b=describe(original[k-1024:k+1024]),describe(y[k-1024:k+1024])
        if a is not None and b is not None:envelopes.append(float(np.std(np.array(a["log_envelope"])-b["log_envelope"])))
    return dict(common_nominal_frames=len(matched),reference_voiced_frames_in_common_interior=len(planned),reference_voiced_frames_full_interior=sum(h>0 and 4000<=k<len(original)-4000 for k,h in ref.items()),median_signed_target_error_cents=float(np.median(d)) if len(d) else None,median_abs_target_error_cents=float(np.median(abs(d))) if len(d) else None,within25=int(np.sum(abs(d)<=25)),within50=int(np.sum(abs(d)<=50)),cepstral_shape_difference_median=float(np.median(envelopes)) if envelopes else None,cepstral_frames=len(envelopes),scope="NOMINAL_CLOCK_PAIRED_MODEL_EVIDENCE_NOT_TRUE_PITCH_OR_LISTENING_QUALITY")
def run(root,out):
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=PIN:raise ValueError("manifest")
    m=json.loads(raw);by={r["ordinal"]:r for r in m["rows"]};model=SwiftPitch();start=time.monotonic()
    out.mkdir(mode=0o700,exist_ok=False);rows=[]
    try:
        for i in (1,11,21):
            r=by[i];p=root/f"pjs{i:03d}.wav"
            if r["split"]!="dev" or sha(p.read_bytes())!=r["audio_sha256"]:raise ValueError("dev pin")
            rate,x=wavfile.read(p)
            if rate!=48000 or x.ndim!=1 or x.dtype.kind!="i":raise ValueError("PCM")
            x=(x.astype(np.float64)/2**(x.dtype.itemsize*8-1)).astype("<f4")
            original,ref,scale=prep(x,model);detuned,dreceipt=render(x,50,method='resample_atempo',preserve_formants=False)
            if np.max(abs(detuned))>1:raise ValueError("injected signal over unit peak")
            y,pitch,sc=prep(detuned,model)
            before=compare(original,y,ref,pitch,0);injection=compare(original,y,ref,pitch,50)
            routes={}
            for name in ("resample_atempo",):
                z,rr=render(detuned,-50,method=name,preserve_formants=False)
                yy,pp,s=prep(z,model);q=compare(original,yy,ref,pp,0)
                dest=out/f"{i:03d}-{name}.wav";wavfile.write(dest,48000,z)
                check_rate,check=wavfile.read(dest)
                if check_rate!=48000 or not np.array_equal(check,z):raise ValueError("render readback")
                routes[name]=dict(render=rr,measure=q,analysis_scale=s,wav_sha256=sha(dest.read_bytes()),wav_bytes=dest.stat().st_size,total_duration_delta_frames=len(z)-len(x))
            rows.append(dict(ordinal=i,source_sha256=r["audio_sha256"],native_frames=len(x),injection=dreceipt,detuned_vs_original=before,detune_target=injection,routes=routes))
        result=dict(format="audio-kg-r31-pitch-render-pilot/1",scope="PRIVATE_DEV_KNOWN_INJECTED_GLOBAL_DETUNE_ONLY",manifest_sha256=PIN,pitch_model_sha256=MODEL_SHA256,rows=rows,wall_seconds=time.monotonic()-start,provider_calls=0,gpu=False,training=False,acceptedClaims=0,production_adoption=False)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b)
        print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":run(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
