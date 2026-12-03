"""Native stem alignment diagnostics, not automatic qualification.
Compare actual first-stream decode to actual Demucs input at its rate/layout;
measure reconstruction lag and correlation at bounded distributed windows.
Length or a single correlation peak is not a proof of individual-stem alignment.
"""
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import correlate,correlation_lags
import sap
from shared_pipeline.bounded_input import run_decoder

def diagnose(clock,source,inp,stems):
    source,inp=Path(source),Path(inp)
    clock.check_source(source)
    R=44100;C=2
    N=sap.mapped(clock.timeline["frame_count"],clock.timeline["sample_rate_hz"],R)
    inf=sf.info(inp)
    geom={k:{"frames":sf.info(p).frames,"rate_hz":sf.info(p).samplerate,"channels":sf.info(p).channels} for k,p in sorted(stems.items())}
    result={"format":"sap-stem-alignment-diagnostic/1","source_frames":clock.timeline["frame_count"],
            "expected_input_frames":N,"input_frames":inf.frames,"input_rate_hz":inf.samplerate,"input_channels":inf.channels,
            "stem_geometry":geom,"input_pcm_equal":False,"windows":[],"qualification":"UNQUALIFIED"}
    if (inf.frames,inf.samplerate,inf.channels)!=(N,R,C) or any(v!={"frames":N,"rate_hz":R,"channels":C} for v in geom.values()):
        result["reason"]="GEOMETRY_MISMATCH";return result
    # Independently decode to the legacy input PCM recipe. Full bounded bytes,
    # not container duration or header equality. Source duration already bounded.
    raw=run_decoder([clock.executables["ffmpeg"],"-v","error","-nostdin","-xerror","-i",source,"-map","0:a:0","-ac","2","-ar","44100","-c:a","pcm_s16le","-f","s16le","-"],120,min(192*1024**2,N*C*2+4096))
    with sf.SoundFile(inp) as h:
        got=h.read(dtype="int16",always_2d=True)
    result["input_pcm_equal"]=got.astype("<i2",copy=False).tobytes()==raw
    if not result["input_pcm_equal"]:
        result["reason"]="TRANSCODE_PCM_MISMATCH";return result
    # At most three two-second windows and a +/-50ms lag search. Use actual
    # stereo channels separately so anti-phase stereo does not vanish.
    W=min(N,2*R);lag_bound=R//20
    for start in sorted({0,max(0,(N-W)//2),max(0,N-W)}):
        original=got[start:start+W].astype(np.float64)/32768.0
        reconstruction=np.zeros_like(original)
        for p in stems.values():
            with sf.SoundFile(p) as h:
                h.seek(start);x=h.read(W,dtype="float32",always_2d=True)
            sap.need(x.shape==original.shape and np.isfinite(x).all(),"alignment sample readback")
            reconstruction+=x
        for channel in range(C):
            a=original[:,channel];b=reconstruction[:,channel]
            a=a-a.mean();b=b-b.mean()
            norm=float(np.linalg.norm(a)*np.linalg.norm(b))
            if norm<=1e-8:continue
            scores=correlate(b,a,mode="full",method="fft")
            lags=correlation_lags(len(b),len(a),mode="full")
            mask=np.abs(lags)<=lag_bound;v=scores[mask]/norm;ls=lags[mask]
            i=int(np.argmax(v))
            result["windows"].append({"start_frame":start,"end_frame":start+W,"channel":channel,
               "peak_lag_frames":int(ls[i]),"peak_correlation":float(v[i]),"zero_lag_correlation":float(v[ls==0][0])})
    clock.check_source(source)
    result["reason"]="DIAGNOSTIC_ONLY_PENDING_ACTUAL_MODEL_QUALIFICATION" if result["windows"] else "NO_NON_SILENT_WINDOWS"
    return result
