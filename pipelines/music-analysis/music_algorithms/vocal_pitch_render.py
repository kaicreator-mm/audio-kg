"""Bounded native PCM global pitch renderer; no note target inference."""
import pathlib,hashlib,subprocess
import numpy as np
FFMPEG_SHA256="bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6"
def render(pcm,cents,*,preserve_formants=True,method="rubberband",ffmpeg="/usr/bin/ffmpeg"):
    x=np.asarray(pcm)
    if x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(abs(x))>1:
        raise ValueError("bounded normalized 48kHz mono float PCM")
    if isinstance(cents,bool) or not np.isfinite(cents) or not -200<=cents<=200 or type(preserve_formants)!=bool:
        raise ValueError("bounded pitch adjustment")
    if method not in ("rubberband","resample_atempo") or (method=="resample_atempo" and preserve_formants):raise ValueError("explicit processing route; no formant preservation for resample")
    if hashlib.sha256(pathlib.Path(ffmpeg).read_bytes()).hexdigest()!=FFMPEG_SHA256:
        raise ValueError("ffmpeg pin")
    if cents==0:return x.copy(),{"route":"IDENTITY_NO_RENDER","input_frames":len(x),"output_frames":len(x),"cents":0}
    ratio=2**(float(cents)/1200);mode="preserved" if preserve_formants else "shifted"
    if method=="rubberband":
        filt=f"rubberband=tempo=1:pitch={ratio:.16g}:formant={mode}:pitchq=quality"
    else:
        native=round(48000*ratio);filt=f"asetrate={native},aresample=48000,atempo={48000/native:.16g}"
    cmd=[ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-threads","1","-filter_threads","1","-f","f32le","-ar","48000","-ac","1","-i","pipe:0","-af",filt,"-c:a","pcm_f32le","-f","f32le","pipe:1"]
    z=subprocess.run(cmd,input=x.tobytes(),capture_output=True,check=True,timeout=45)
    if z.stderr or not 0<len(z.stdout)<=4*(len(x)+48000) or len(z.stdout)%4:raise ValueError("render output geometry")
    y=np.frombuffer(z.stdout,dtype="<f4").copy()
    if not np.isfinite(y).all():raise ValueError("nonfinite render")
    return y,{"route":method.upper()+"_GLOBAL_PITCH","ffmpeg_sha256":FFMPEG_SHA256,"filter":filt,"cents":float(cents),"input_frames":len(x),"output_frames":len(y),"duration_delta_frames":len(y)-len(x),"peak":float(np.max(abs(y))),"over_unit_samples":int(np.sum(abs(y)>1)),"input_sha256":hashlib.sha256(x.tobytes()).hexdigest(),"output_sha256":hashlib.sha256(y.tobytes()).hexdigest()}
