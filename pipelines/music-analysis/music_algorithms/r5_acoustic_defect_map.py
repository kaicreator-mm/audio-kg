"""R5 B01 read-only native stereo evidence map; not edit authority."""
import hashlib
import json
import numpy as np
from .r49_mix_observation import observe
from .r49_offset_diagnostic import diagnose_offset
from .r46_mix_headroom import measure

VERSION = "r5-b01-v1"
PINS = {"mix":"61981de31f1f8ddb028e93096078b4a4b7dd6a09",
        "offset":"cca55d9c013fcf01ac4651bfbcd8c461d2a38e79",
        "peak":"4463d2a50f7324e18a39e0b4df138a3b17f58a51"}

def defect_map(x, rate, *, expected_pcm_sha256, clock_id):
    if (type(rate) is not int or rate not in (44100, 48000)
        or not isinstance(x, np.ndarray) or x.dtype != np.dtype("<f4")
        or x.ndim != 2 or x.shape[1] != 2 or not rate <= len(x) <= 300*rate
        or not np.isfinite(x).all() or np.max(np.abs(x)) > 2):
        raise ValueError("NATIVE_STEREO_GEOMETRY")
    digest = hashlib.sha256(x.tobytes()).hexdigest()
    if digest != expected_pcm_sha256 or not isinstance(clock_id,str) or not 0 < len(clock_id) <= 256:
        raise ValueError("SOURCE_OR_CLOCK")
    n = len(x)
    events = []
    def emit(family, support, feature, comparator, alternatives, *, channel=None, halo=0, status="OBSERVED"):
        a,b = map(int,support)
        event = dict(version=VERSION,source_pcm_sha256=digest,clock_id=clock_id,
                     support=[a,b],halo=[max(0,a-halo),min(n,b+halo)],
                     family=family,channel=channel,feature=feature,comparator=comparator,
                     severity="UNASSESSED",confidence="MEASUREMENT_ONLY" if status=="OBSERVED" else "UNASSESSED",
                     intent="UNKNOWN",protection="UNKNOWN",alternative_hypotheses=alternatives,
                     evidence_pins=PINS.copy(),status=status)
        event["id"]=hashlib.sha256(json.dumps(event,sort_keys=True,allow_nan=False).encode()).hexdigest()
        events.append(event)
    m=observe(x,rate)
    try:
        peak=measure(x,rate)
    except (ValueError,OSError,RuntimeError) as exc:
        peak=None
        emit("true_peak",[0,n],{"unavailable":type(exc).__name__},"finite grid + EBU",
             ["meter unavailable"],status="UNKNOWN")
    except __import__("subprocess").SubprocessError as exc:
        peak=None
        emit("true_peak",[0,n],{"unavailable":type(exc).__name__},"finite grid + EBU",
             ["meter unavailable"],status="UNKNOWN")
    if peak is not None and peak["conservative_peak_db"] is not None and peak["conservative_peak_db"]>0:
        emit("true_peak",[0,n],peak,"0 dBFS engineering reference; not perceptual target",["intersample overshoot","decoder overshoot"],halo=32)
    for r in m["over_unity_windows"]:
        emit("decoded_overunity",[r["first"],r["last"]+1],r,"absolute PCM > 1",["decode overshoot","level scaling"],channel=r["channel"])
    for r in m["plateau_candidates"]:
        emit("plateau",r["range"],r,"near-constant high amplitude >=3 samples",["intentional limiting","synth waveform","clipping"],channel=r["channel"])
    for r in m["second_difference_top"]:
        emit("transient",r["range"],r,"second difference >=0.15 and robust score >=20",["percussion","edit boundary","click"],channel=r["channel"],halo=2)
    offset=diagnose_offset(x,rate) if n>=12*rate else None
    if offset is None:
        emit("dc",[0,n],{"reason":"duration <12s"},"12s minimum",["slow waveform"],status="UNKNOWN")
    else:
        for r in offset["channels"]:
            if r["state"]=="STABLE_OFFSET_CANDIDATE":
                emit("dc",[0,n],r,"1s/4s offset persistence",["subsonic waveform","DC offset"],channel=r["channel"])
    # 20ms nonoverlapping native windows. Contextual dropout only when a quiet
    # run is bracketed by active audio; silence at an edge is not a dropout.
    block=rate//50
    windows=n//block
    rms=np.empty((windows,2))
    for i in range(windows):
        y=x[i*block:(i+1)*block].astype(np.float64)
        rms[i]=np.sqrt(np.mean(y*y,axis=0))
    quiet=np.max(rms,axis=1)<1e-4
    active=np.max(rms,axis=1)>0.01
    edges=np.flatnonzero(np.diff(np.r_[False,quiet,False]))
    for a,b in zip(edges[::2],edges[1::2]):
        if b-a>=2 and a>=2 and b+2<=windows and active[a-2:a].all() and active[b:b+2].all():
            emit("dropout_candidate",[a*block,b*block],{"quiet_windows":int(b-a)},
                 ">=40ms quiet, 40ms active on both sides",["intentional rest","gate","dropout"],halo=2*block)
    # Spectral and dynamic descriptors are contextual measurements, not
    # genre-independent fault thresholds. Aggregate 1s windows; no noise label
    # without an independently justified noise reference.
    rows=[]
    taper=np.hanning(block)
    f=np.fft.rfftfreq(block,1/rate)
    bands=[(20,150),(150,2000),(2000,6000),(6000,rate/2+1)]
    for a in range(0,n,rate):
        b=min(a+rate,n); power=np.zeros((len(f),2)); k=0
        for j in range(a,b-block+1,block):
            z=x[j:j+block].astype(np.float64)*taper[:,None]
            power+=abs(np.fft.rfft(z,axis=0))**2;k+=1
        if not k: continue
        total=power.sum(axis=0)
        frac=[(power[(f>=lo)&(f<hi)].sum(axis=0)/np.maximum(total,1e-30)).tolist() for lo,hi in bands]
        rows.append(dict(support=[a,b],band_power_fraction=frac,
                         rms_dbfs=m["window_rows"][a//rate]["rms_dbfs"]))
    level=np.max(rms,axis=1)
    active_levels=level[level>1e-4]
    dynamic=None if not len(active_levels) else float(20*np.log10(np.percentile(active_levels,95)/max(np.percentile(active_levels,10),1e-15)))
    emit("tonal_balance",[0,n],{"bands_hz":[list(b) for b in bands],"windows":rows},
         "within-source context only",["arrangement","instrumentation","mix balance"])
    emit("dynamics",[0,n],{"active_rms_p95_p10_db":dynamic},
         "active 20ms RMS percentile spread; no target",["arrangement","compression","phrasing"])
    emit("noise",[0,n],{"reason":"no independent noise-only reference"},
         "noise reference required",["room tone","music texture","noise"],status="UNKNOWN")
    return dict(schema=VERSION,source_pcm_sha256=digest,clock_id=clock_id,
                geometry={"frames":n,"rate":rate,"channels":2},events=events,
                peak_measurement=peak,offset_measurement=offset,
                coverage={"plateau_total":m["plateau_run_count"],"plateau_retained":len(m["plateau_candidates"]),
                          "transient_total":m["second_difference_candidate_count"],"transient_retained":len(m["second_difference_top"])},
                source_binding="CALLER_CLOCK_REBIND_REQUIRED",execution_authority=False,edit_eligible=False)
