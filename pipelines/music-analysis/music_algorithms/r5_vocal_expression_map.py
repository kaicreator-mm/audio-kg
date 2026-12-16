"""R5 B02 bounded native-clock vocal evidence; never grants editing."""
import hashlib
import json
import numpy as np
from scipy.signal import resample_poly
from .r46_pitch_observe import _frame_pitch
from .separation import si_sdr

VERSION = "r5-b02-v1"
PINS = {"pitch":"869b1028610f918e9eb976b2e8f671290a1fa2d4",
        "separation":"7ba22ed8e289966bccf898d465f30d33f5e4b929"}

def _digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()

def _pcm(x, rate):
    return (isinstance(x,np.ndarray) and x.dtype==np.dtype("<f4")
            and x.ndim==2 and x.shape[1]==2 and rate//5<=len(x)<=30*rate
            and np.isfinite(x).all() and np.max(np.abs(x))<=2)

def _pitch(x, rate):
    # Only the analysis window is resampled; its support stays on the native
    # clock. Zero-padded FIR boundary is inside this window, not an edit halo.
    y=x.astype(np.float64)
    if rate==44100:
        y=resample_poly(y,160,147)
    if len(y)!=1920:
        raise ValueError("PITCH_WINDOW")
    return _frame_pitch(y)

def vocal_map(mix, rate, *, clock_id, expected_mix_sha256,
              vocal=None, other=None, expected_stem_hashes=None,
              reference_pair=None, expected_reference_hashes=None):
    if type(rate) is not int or rate not in (44100,48000) or not _pcm(mix,rate):
        raise ValueError("NATIVE_GEOMETRY")
    origin=_digest(mix)
    if origin!=expected_mix_sha256 or not isinstance(clock_id,str) or not 0<len(clock_id)<=256:
        raise ValueError("SOURCE_OR_CLOCK")
    n=len(mix); events=[]
    def emit(family, support, feature, alternatives, status="OBSERVED"):
        e=dict(version=VERSION, source_pcm_sha256=origin,clock_id=clock_id,
               family=family,support=list(map(int,support)),halo=list(map(int,support)),
               feature=feature,comparator="contextual observation; no target",
               alternative_hypotheses=alternatives,status=status,
               severity="UNASSESSED",confidence="MEASUREMENT_ONLY" if status=="OBSERVED" else "UNASSESSED",
               intent="UNKNOWN",protection="UNKNOWN",evidence_pins=PINS.copy())
        e["id"]=hashlib.sha256(json.dumps(e,sort_keys=True,allow_nan=False).encode()).hexdigest()
        events.append(e)
    result=dict(schema=VERSION,source_pcm_sha256=origin,clock_id=clock_id,
                geometry=dict(rate=rate,frames=n,channels=2),events=events,pitch_frames=[],
                source_binding="CALLER_CLOCK_AND_STEM_PROVENANCE_REBIND_REQUIRED",
                execution_authority=False,edit_eligible=False,reference_state="UNKNOWN",
                separation_confidence="UNKNOWN",stem_hashes=None)
    def hold(reason):
        result["state"]="HOLD"
        result["reason"]=reason
        for f in ("pitch","vibrato","phrasing","breath","diction","timing","dynamics"):
            emit(f,[0,n],{"reason":reason},["insufficient vocal evidence"],"UNKNOWN")
        return result
    if vocal is None or other is None:
        return hold("MIXED_ONLY")
    if not all(_pcm(z,rate) and z.shape==mix.shape for z in (vocal,other)):
        return hold("STEM_GEOMETRY")
    hashes=(_digest(vocal),_digest(other))
    if not isinstance(expected_stem_hashes,(list,tuple)) or tuple(expected_stem_hashes)!=hashes:
        return hold("STEM_BINDING")
    result["stem_hashes"]=list(hashes)
    m,v,o=(z.astype(np.float64) for z in (mix,vocal,other))
    energy=float(np.sum(m*m))
    if energy<=1e-12:
        return hold("SILENT_MIX")
    closure=float(np.sum((m-v-o)**2)/energy)
    result["reconstruction_residual"]=closure
    if closure>1e-4:
        return hold("MIXTURE_RESIDUAL")
    if np.sum(v*v)<=1e-12:
        return hold("SILENT_VOCAL")
    result["separation_confidence"]="UNQUALIFIED_RECONSTRUCTION_ONLY"
    if reference_pair is not None:
        if (not isinstance(reference_pair,(list,tuple)) or len(reference_pair)!=2
            or not all(_pcm(z,rate) and z.shape==mix.shape for z in reference_pair)
            or not isinstance(expected_reference_hashes,(list,tuple))
            or tuple(expected_reference_hashes)!=tuple(_digest(z) for z in reference_pair)):
            return hold("REFERENCE_BINDING")
        rv,ro=(z.astype(np.float64) for z in reference_pair)
        if np.sum((m-rv-ro)**2)>1e-10*energy:
            return hold("REFERENCE_CLOSURE")
        result["reference_state"]="SUPPLIED_PAIR_NOT_INDEPENDENTLY_QUALIFIED"
        result["reference_hashes"]=list(expected_reference_hashes)
        result["reference_metrics"]={"vocal_si_sdr":si_sdr(rv,v),"other_si_sdr":si_sdr(ro,o)}
    half=rate//50; hop=half
    rows=result["pitch_frames"]
    for t in range(half,n-half+1,hop):
        a,b=t-half,t+half
        vf,of=v[a:b],o[a:b]
        rms=np.sqrt(np.mean(vf*vf,axis=0))
        ch=int(np.argmax(rms))
        p=_pitch(vf[:,ch],rate)
        q=_pitch(of[:,ch],rate)
        shared=abs(float(np.sum(vf*of)))/max(1e-20,float(np.linalg.norm(vf)*np.linalg.norm(of)))
        state="OBSERVED_UNQUALIFIED" if p is not None else "UNKNOWN_F0"
        if p is not None and q is not None and abs(1200*np.log2(p[0]/q[0]))<45 and shared>.25:
            state="AMBIGUOUS_SHARED_PERIODICITY"
        if p is not None and rms[1-ch]>.5*rms[ch]:
            p2=_pitch(vf[:,1-ch],rate)
            if p2 is None or abs(1200*np.log2(p[0]/p2[0]))>45:
                state="AMBIGUOUS_STEREO_PERIODICITY"
        rows.append(dict(sample=t,support=[a,b],channel=ch,state=state,
                         f0_hz=float(p[0]) if state=="OBSERVED_UNQUALIFIED" else None,
                         periodicity=float(p[1]) if state=="OBSERVED_UNQUALIFIED" else None,
                         rms=float(rms[ch]),shared_periodicity_proxy=shared))
    # Contiguous voiced segments; never bridge unvoiced/ambiguous frames.
    voiced=np.array([r["f0_hz"] is not None for r in rows],dtype=bool)
    edges=np.flatnonzero(np.diff(np.r_[False,voiced,False]))
    for a,b in zip(edges[::2],edges[1::2]):
        rr=rows[a:b]; support=[rr[0]["support"][0],rr[-1]["support"][1]]
        f=np.array([r["f0_hz"] for r in rr]); cents=1200*np.log2(f/np.median(f))
        emit("pitch",support,{"median_hz":float(np.median(f)),"spread_cents":float(np.ptp(cents)),
                             "voiced_frames":len(rr)},["note center","portamento","expressive deviation"])
        if len(rr)>=50:
            t=np.arange(len(rr))*hop/rate
            residual=cents-np.polyval(np.polyfit(t,cents,1),t)
            freq=np.fft.rfftfreq(len(rr),hop/rate)
            spectrum=abs(np.fft.rfft(residual*np.hanning(len(rr))))**2
            band=(freq>=3)&(freq<=9)
            if np.any(band) and spectrum.sum()>1e-12:
                k=np.flatnonzero(band)[np.argmax(spectrum[band])]
                concentration=float(spectrum[k]/spectrum[1:].sum())
                depth=float(np.percentile(residual,95)-np.percentile(residual,5))/2
                if depth>=10 and concentration>=.25:
                    emit("vibrato",support,{"rate_hz":float(freq[k]),"half_p90_range_cents":depth,
                                           "spectral_concentration":concentration},
                         ["intentional vibrato","pitch modulation","estimator error"])
        levels=np.array([r["rms"] for r in rr])
        emit("phrasing",support,{"voiced_span_frames":len(rr),"rms_p90_p10_db":
             float(20*np.log10(max(np.percentile(levels,90),1e-15)/max(np.percentile(levels,10),1e-15)))},
             ["musical phrasing","vowel changes","stem leakage"])
    if not voiced.any():
        emit("pitch",[0,n],{"reason":"no unambiguous periodic frames"},["unvoiced","bleed","estimator refusal"],"UNKNOWN")
    if not any(e["family"]=="vibrato" for e in events):
        emit("vibrato",[0,n],{"reason":"no supported periodic modulation"},["straight tone","insufficient support"],"UNKNOWN")
    if not any(e["family"]=="phrasing" for e in events):
        emit("phrasing",[0,n],{"reason":"no supported voiced segment"},["unvoiced","bleed"],"UNKNOWN")
    for f in ("breath","diction","timing"):
        emit(f,[0,n],{"reason":"independent phonetic or musical intent reference unavailable"},
             ["breath","consonant","intentional timing","accompaniment"],"UNKNOWN")
    levels=np.array([r["rms"] for r in rows])
    active=levels[levels>.005]
    emit("dynamics",[0,n],{"active_rms_p90_p10_db":None if not len(active) else float(
         20*np.log10(np.percentile(active,90)/np.percentile(active,10)))},
         ["phrasing","vowel","compression","stem leakage"])
    result["state"]="OBSERVATION"
    result["coverage"]={"pitch_frames":len(rows),"observed_voiced_frames":int(voiced.sum()),
                        "unresolved_frames":int(len(rows)-voiced.sum())}
    return result
