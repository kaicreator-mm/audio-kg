"""Bounded FFmpeg atempo two-segment comparator, not a production editor."""
import hashlib,shutil,subprocess
from pathlib import Path
import numpy as np
from .vocal_production_dsp import _pcm

FFMPEG_SHA="bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6"
def binary():
    p=shutil.which("ffmpeg")
    if not p or hashlib.sha256(Path(p).read_bytes()).hexdigest()!=FFMPEG_SHA:
        raise ValueError("pinned FFmpeg unavailable")
    return p
def atempo_local(pcm,source_anchor,target_anchor,start,stop,*,explicit_dev=False):
    x=_pcm(pcm)
    if explicit_dev is not True:return x.copy(),dict(route="NO_CHANGE")
    if any(type(k) is not int for k in (source_anchor,target_anchor,start,stop)) or not 0<=start<source_anchor<stop<=len(x) or not start<target_anchor<stop or not 24000<=stop-start<=144000 or target_anchor-source_anchor!=1920 or min(source_anchor-start,stop-source_anchor,target_anchor-start,stop-target_anchor)<9600:
        raise ValueError("bounded anchor")
    exe=binary();pieces=[];details=[]
    for a,b,n in ((start,source_anchor,target_anchor-start),(source_anchor,stop,stop-target_anchor)):
        tempo=(b-a)/n
        q=subprocess.run([exe,"-v","error","-nostdin","-xerror","-f","f32le","-ar","48000","-ac","1","-i","pipe:0","-af",f"atempo={tempo:.17g}","-f","f32le","-acodec","pcm_f32le","pipe:1"],input=x[a:b].tobytes(),capture_output=True,check=True,timeout=20)
        if len(q.stdout)%4 or not q.stdout or q.stderr:raise ValueError("baseline decode")
        v=np.frombuffer(q.stdout,dtype="<f4")
        if not np.isfinite(v).all():raise ValueError("baseline finite")
        details.append(dict(input_frames=b-a,target_frames=n,raw_frames=len(v),raw_minus_target=len(v)-n,tempo=tempo))
        pieces.append(np.pad(v[:n],(0,max(0,n-len(v)))))
    v=np.concatenate(pieces).astype(float);fade=960;w=np.ones(len(v))
    edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1));w[:fade]=edge;w[-fade:]=edge[::-1]
    y=x.copy();y[start:stop]=((1-w)*x[start:stop].astype(float)+w*v).astype("<f4")
    if len(y)!=len(x) or not np.isfinite(y).all() or np.max(abs(y))>1:raise ValueError("unsafe baseline")
    return y,dict(route="DEV_FFMPEG_ATEMPO_TWO_SEGMENTS",ffmpeg_sha256=FFMPEG_SHA,start=start,stop=stop,source_anchors=[start,source_anchor,stop],target_anchors=[start,target_anchor,stop],segments=details,fade_frames=fade,junction="NO_INNER_CROSSFADE",frames=len(y),input_sha256=hashlib.sha256(x.tobytes()).hexdigest(),output_sha256=hashlib.sha256(y.tobytes()).hexdigest())
