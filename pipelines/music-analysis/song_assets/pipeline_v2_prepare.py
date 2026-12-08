"""P02 local preparation: one native decode, measured diagnostics, preseal.

No source acquisition, resampling, provider upload or stem alignment here.
The owning execution controller supplies current authority and persists
the exact PCM/receipt using existing stage storage.
"""
import hashlib
import numpy as np
import sap_v2_contract as c
import pipeline_v2_intent as p
from source_clock import NativeClock

def prepare(path, source, *, duration="standard-120", authorize):
    actual=p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    c.need(actual==source and callable(authorize) and authorize(actual) is True,
           "prepare source authority")
    native=NativeClock(path,source["content_sha256"],duration=duration,keep_pcm=True,measure_quality=True)
    return _finish(actual,native)

def prepare_retained(path,source,receipt,pcm,expected_native_sha,*,duration="standard-120",authorize,authorize_receipt):
    """Use previously admitted exact native PCM; same P02 wire contract.

    The owner must resolve current source and receipt authority. No fallback
    decode on failure; the selected duration and decoder are pinned.
    """
    actual=p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    c.need(actual==source and callable(authorize) and authorize(actual) is True,
           "prepare source authority")
    c.need(c.pin(expected_native_sha) and hashlib.sha256(c.canonical(receipt)).hexdigest()==expected_native_sha
           and receipt["source_sha256"]==actual["content_sha256"] and receipt["source_bytes"]==actual["bytes"]
           and receipt["recipe"]["duration_profile"]==duration
           and callable(authorize_receipt) and authorize_receipt(receipt,expected_native_sha,actual) is True,
           "prepare retained authority")
    native=NativeClock.restore(path,receipt,pcm,authorize=lambda r:r==receipt)
    from acoustic_quality import measure
    native.acoustic_quality=measure(native.pcm,native.timeline["sample_rate_hz"],native.executables["ffmpeg"])
    native.check_source(path)
    return _finish(actual,native)

def _finish(actual,native):
    clock={k:native.timeline[k] for k in ("sample_rate_hz","frame_count","source_channels")}
    c.clock_check(clock)
    quality=native.acoustic_quality
    c.need(quality["sample_rate_hz"]==clock["sample_rate_hz"] and
           quality["frame_count"]==clock["frame_count"] and
           quality["channels"]==clock["source_channels"],"quality clock drift")
    raw=native.pcm.tobytes(order="C")
    c.need(len(raw)==native.receipt["decoded_pcm_bytes"] and
           hashlib.sha256(raw).hexdigest()==native.receipt["decoded_pcm_sha256"],"prepared PCM bytes")
    # Low-cost existing diagnostics only. Periodicity alternatives are not
    # reliable beat or meter labels. No new signal estimation duplicated.
    body=dict(format="audio-kg-v2-prepared-source/1",source=actual,clock=clock,
              native=native.receipt,quality=quality,acceptedClaims=0)
    return c.canonical(body),native.pcm

def verify_pcm(raw, pcm, expected_sha, source):
    import json
    c.need(c.pin(expected_sha) and hashlib.sha256(raw).hexdigest()==expected_sha,"prepare anchor")
    obj=json.loads(raw)
    c.need(obj.get("format")=="audio-kg-v2-prepared-source/1" and c.canonical(obj)==raw
           and obj["source"]==source and obj["acceptedClaims"]==0,"prepare identity")
    clock=obj["clock"];c.clock_check(clock)
    n=obj["native"];q=obj["quality"]
    c.need(n["source_sha256"]==source["content_sha256"] and n["source_bytes"]==source["bytes"]
           and all(n["timeline"][k]==v for k,v in clock.items()) and
           q["sample_rate_hz"]==clock["sample_rate_hz"] and q["frame_count"]==clock["frame_count"]
           and q["channels"]==clock["source_channels"],"prepare clock drift")
    c.need(isinstance(pcm,np.ndarray) and pcm.dtype==np.dtype("<f4") and
           pcm.shape==(clock["frame_count"],clock["source_channels"]) and
           np.isfinite(pcm).all(),"prepare PCM geometry")
    b=pcm.tobytes(order="C")
    c.need(len(b)==n["decoded_pcm_bytes"] and hashlib.sha256(b).hexdigest()==n["decoded_pcm_sha256"],
           "prepare PCM drift")
    return obj

def preseal(raw, pcm, expected_sha, source, intent_sha, *, verify_intent):
    """Bind the actual native decoded full-song PCM for a local snapshot.

    This is NOT an upload-ready encoded artifact or permission receipt.
    P06 must bind the actual authorized transmitted audio bytes and mapping
    if the selected provider requires transcoding, using the same clock.
    """
    obj=verify_pcm(raw,pcm,expected_sha,source)
    c.need(c.pin(intent_sha) and callable(verify_intent) and
           verify_intent(intent_sha,source,expected_sha) is True,"preseal intent authority")
    clock=obj["clock"];n=obj["native"];q=obj["quality"]
    mapping=dict(format="audio-kg-native-pcm-map/1",source_sha256=source["content_sha256"],
                 clock=clock,recipe_sha256=n["recipe_sha256"],pcm_sha256=n["decoded_pcm_sha256"])
    audio=dict(sha256=n["decoded_pcm_sha256"],bytes=n["decoded_pcm_bytes"],
               start_frame=0,end_frame=clock["frame_count"],mapping_sha256=p.digest(mapping))
    evidence={"source-clock":{"sha256":p.digest(n),"provenance_sha256":expected_sha,"locator":"#/native"},
              "decoded-quality":{"sha256":p.digest(q),"provenance_sha256":expected_sha,"locator":"#/quality"}}
    snapshot=c.snapshot(intent_sha,source["content_sha256"],clock,n["recipe_sha256"],audio,evidence,
                        {"stems":"not yet processed","musical_events":"not yet processed","lyrics":"not yet processed"})
    return snapshot,c.canonical(mapping)
