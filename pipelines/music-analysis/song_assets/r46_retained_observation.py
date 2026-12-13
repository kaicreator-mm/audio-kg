"""Generated retained four-stem bridge. No model dispatch or real-route authority."""
import hashlib, io, json, pathlib, wave
import numpy as np
from scipy.signal import resample_poly
from . import retained_separation as retained
from music_algorithms.separation import evaluate
from music_algorithms.r46_temporal_observation import observe_temporal
from music_algorithms.r46_vocal_observation import digest

def _refuse(reason,**extra):
    return dict(state="ABSTAIN",reason=reason,execution_authority=False,**extra)

def _receipt(root,name,pins):
    p=retained._file(root,"phase-demucs/"+name+".json")
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=pins[name]:
        raise ValueError("receipt drift")
    return json.loads(data)

def _read(root,row,start,stop):
    # Decode the same verified bytes; do not silently repair geometry.
    p=retained._file(root,row["path"])
    data=p.read_bytes()
    if len(data)!=row["bytes"] or hashlib.sha256(data).hexdigest()!=row["sha256"]:
        raise ValueError("artifact drift")
    with wave.open(io.BytesIO(data),"rb") as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getcomptype())!=(44100,2,2,"NONE") or w.getnframes()!=row["pcm"]["frames"]:
            raise ValueError("geometry")
        w.setpos(start)
        z=w.readframes(stop-start)
    if len(z)!=(stop-start)*4:
        raise ValueError("truncated window")
    return (np.frombuffer(z,dtype="<i2").reshape(-1,2).astype("<f4")/32768).astype("<f4")

def observe_retained_generated(root,pins,*,track,expected_input_sha256,native_clock,analysis_clock,
                               start,stop,channel,authorize,generated_dev=False):
    if generated_dev is not True:
        return _refuse("GENERATED_SCOPE_REQUIRED")
    if track not in ("synthetic-a","synthetic-b"):
        return _refuse("GENERATED_TRACK_REQUIRED")
    if not all(isinstance(c,str) and 0<len(c)<=256 for c in (native_clock,analysis_clock)) or native_clock==analysis_clock:
        return _refuse("DISTINCT_CLOCKS_REQUIRED")
    if type(channel) is not int or channel not in (0,1):
        return _refuse("EXPLICIT_CHANNEL_REQUIRED")
    if type(start) is not int or type(stop) is not int or not 0<=start<stop or not 4410<=stop-start<=30*44100:
        return _refuse("WINDOW_GEOMETRY")
    root=pathlib.Path(root)
    try:
        report=retained.verify(root,pins,authorize=authorize)
        req=_receipt(root,"request",pins);res=_receipt(root,"child-result",pins)
        # Generated engineering fixtures must explicitly declare their role.
        # No historical receipt is promoted or relabeled here.
        if req.get("fixture_scope")!="GENERATED_ENGINEERING_ONLY" or set(req["inputs"])-{"synthetic-a","synthetic-b"}:
            return _refuse("GENERATED_RECEIPT_REQUIRED")
        inp=req["inputs"][track]["separation_input"]
        if inp["sha256"]!=expected_input_sha256 or stop>inp["pcm"]["frames"]:
            return _refuse("SOURCE_OR_WINDOW_BINDING")
        rows=res["outputs"][track]
        x=_read(root,inp,start,stop)
        stems={k:_read(root,rows[k],start,stop) for k in retained.ROLES}
        native=evaluate(x,stems)
    except (ValueError,TypeError,KeyError,OSError,AttributeError,wave.Error):
        return _refuse("RETAINED_VERIFICATION_FAILED")
    # Preserve native stereo diagnostics; analyze only an explicit channel.
    # 48k observation view uses separate clock with exact rational coordinate map.
    other=sum((stems[k][:,channel].astype(float) for k in ("bass","drums","other")))
    view=[resample_poly(z.astype(float),160,147).astype("<f4")
          for z in (x[:,channel],stems["vocals"][:,channel],other)]
    n=((stop-start)*160+146)//147
    if any(len(z)!=n or not np.isfinite(z).all() or np.max(np.abs(z))>1 for z in view):
        return _refuse("ANALYSIS_VIEW_GEOMETRY",native_diagnostics=native)
    obs=observe_temporal(*view,clock_id=analysis_clock,expected_hashes=[digest(z) for z in view],generated_dev=True)
    return dict(state="OBSERVATION" if obs["state"]=="OBSERVATION" else "ABSTAIN",
                native_clock=native_clock,native_rate=44100,native_window=[start,stop],
                native_diagnostics=native,retained_report=report,source_sha256=expected_input_sha256,
                stem_sha256={k:rows[k]["sha256"] for k in retained.ROLES},
                analysis_view=dict(clock_id=analysis_clock,rate=48000,frames=n,channel=channel,
                    native_origin=start,native_samples_per_view_sample=[147,160],
                    mapping="native_sample = native_origin + view_sample * 147/160",
                    resampler="scipy.signal.resample_poly",up=160,down=147,
                    acoustic_alignment="NOT_ASSESSED"),
                observation=obs,lead_harmony_state="UNKNOWN",model_inference="NOT_RUN",
                execution_authority=False,quality="NOT_ASSESSED")
