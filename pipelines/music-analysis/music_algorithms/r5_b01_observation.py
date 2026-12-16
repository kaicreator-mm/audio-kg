"""R5 B01 read-only native stereo observation; no defect or edit authorization."""
import hashlib
import json
import math
import subprocess
import numpy as np
from .r49_mix_observation import observe
from .r49_offset_diagnostic import diagnose_offset
from .r46_mix_headroom import measure

POLICY = "R5_B01_OBSERVATION_V1"

def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def _pin(v):
    return isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)

def _db(v):
    return float(20 * math.log10(v)) if v > 0 else None

def build_defect_map(x, rate, *, source_binding, clock_id, expected_pcm_sha256):
    """Bind observations to the caller's admitted native clock; caller verifies raw/receipt.
    No rendering, media admission, or claim of source-specific intent is performed.
    """
    if (not isinstance(source_binding, dict) or
        not all(_pin(source_binding.get(k)) for k in ("raw_sha256", "receipt_sha256")) or
        not _pin(clock_id) or not _pin(expected_pcm_sha256)):
        raise ValueError("SOURCE_BINDING")
    raw = observe(x, rate)
    if raw["pcm_sha256"] != expected_pcm_sha256:
        raise ValueError("PCM_MISMATCH")
    n = len(x)
    source = dict(raw_sha256=source_binding["raw_sha256"], receipt_sha256=source_binding["receipt_sha256"],
                  pcm_sha256=expected_pcm_sha256, clock_id=clock_id, rate=rate, frames=n, channels=2)
    events = []
    def event(family, a, b, feature, comparator, hypotheses, channel=None, status="OBSERVED"):
        payload = dict(source=source, family=family, support=[int(a), int(b)], halo_frames=0,
                       channel=channel, measured_feature=feature, comparator=comparator,
                       severity=None, confidence=None, intent="UNKNOWN", protection="UNKNOWN",
                       alternative_hypotheses=hypotheses, status=status, evidence_policy=POLICY)
        events.append(dict(id=_sha(payload), **payload))
    for row in raw["over_unity_windows"]:
        event("DECODED_OVERUNITY", row["first"], row["last"]+1,
              {"count":row["count"], "peak_dbfs":row["peak_dbfs"]}, {"abs_sample_gt":1.0},
              ["decoder_overshoot", "mastering_level"], row["channel"])
    for row in raw["plateau_candidates"]:
        event("HIGH_LEVEL_PLATEAU", *row["range"], {"polarity":row["polarity"]},
              {"minimum_amplitude":0.8,"edge_tolerance":1e-5}, ["intentional_waveform", "clipping"], row["channel"])
    for row in raw["second_difference_top"]:
        event("TRANSIENT_OUTLIER", *row["range"], {"second_difference":row["second_difference"],"robust_score":row["robust_score"]},
              {"absolute_min":0.15,"robust_min":20}, ["percussion", "consonant", "discontinuity"], row["channel"])
    try:
        headroom = measure(x, rate)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        headroom = {"state":"UNKNOWN","reason":type(exc).__name__}
    if headroom.get("conservative_peak_db") is not None:
        event("HEADROOM",0,n,headroom,{"reference_ceiling_db":-1.0},
              ["intentional_mastering", "intersample_peak"])
    else:
        event("HEADROOM",0,n,headroom,{},["insufficient_meter_evidence"],status="UNKNOWN")
    offset = diagnose_offset(x, rate) if n >= 12*rate else None
    if offset is not None:
        for row in offset["channels"]:
            if row["state"] == "STABLE_OFFSET_CANDIDATE":
                event("STABLE_OFFSET",0,n,row,{"median_abs_min":.001},
                      ["constant_offset","very_slow_waveform"],row["channel"])
    else:
        event("STABLE_OFFSET",0,n,{},{"minimum_seconds":12},["insufficient_duration"],status="UNKNOWN")
    # Native one-second spectral and level windows. Low energy is not noise or dropout truth.
    spectral=[]; levels=[]
    for a in range(0,n,rate):
        b=min(a+rate,n)
        if b-a < rate//4: continue
        y=x[a:b].astype(np.float64)
        rms=np.sqrt(np.mean(y*y,axis=0))
        levels.append((a,b,rms))
        win=np.hanning(len(y))[:,None]
        p=np.abs(np.fft.rfft(y*win,axis=0))**2
        f=np.fft.rfftfreq(len(y),1/rate)
        total=p.sum(axis=0)
        bands=[(20,200),(200,2000),(2000,6000),(6000,rate/2+1)]
        fractions=[np.divide(p[(f>=lo)&(f<hi)].sum(axis=0),total,out=np.zeros(2),where=total>0).tolist() for lo,hi in bands]
        spectral.append({"support":[a,b],"rms_dbfs":[_db(v) for v in rms],"band_power_fraction":fractions,
                         "band_edges_hz":bands})
    for i,(a,b,rms) in enumerate(levels):
        for ch in (0,1):
            if rms[ch] <= 1e-4:
                adjacent = i>0 and i+1<len(levels) and min(levels[i-1][2][ch],levels[i+1][2][ch])>=.01
                event("LOCAL_LOW_ENERGY" if adjacent else "LOW_ENERGY",a,b,{"rms_dbfs":_db(rms[ch])},
                      {"quiet_rms_max":1e-4,"neighbor_active_rms_min":.01},
                      ["musical_rest","dropout","fade","quiet_recording"],ch)
    # Contextual summaries; no threshold-based harshness or noise classification.
    event("TONAL_BALANCE",0,n,{"windows":spectral},{"reference":"UNAVAILABLE"},
          ["arrangement","instrumentation","spectral_imbalance"])
    dynamic = []
    for ch in (0,1):
        valid=[_db(v[ch]) for _,_,v in levels if v[ch]>1e-4]
        dynamic.append(float(np.percentile(valid,90)-np.percentile(valid,10)) if len(valid)>=3 else None)
    event("DYNAMICS",0,n,{"active_window_rms_p90_p10_db":dynamic},{"reference":"UNAVAILABLE"},
          ["intentional_dynamics","compression","arrangement"])
    event("NOISE_ARTIFACT",0,n,{},{"reference":"UNAVAILABLE"},
          ["instrumental_texture","noise","codec_artifact"],status="UNKNOWN")
    return dict(schema=POLICY, source=source, events=events, measurement=raw,
                offset=offset, headroom=headroom, status="OBSERVATION_ONLY",
                evidence_scope="CALLER_SOURCE_CLOCK_REBIND_REQUIRED", execution_authority=False)
