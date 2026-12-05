"""P02 local WAV adapter. No upload or external permission grant."""
import hashlib
import json
import pipeline_v2_prepare as prep
import pipeline_v2_pcm as pcm
import sap_v2_contract as c
from music_algorithms.encoding import encode_pcm16

def make(prepared, samples, prepared_sha, source, intent_sha, start, end, *,
         authorize_local, verify_intent, max_bytes):
    obj=prep.verify_pcm(prepared,samples,prepared_sha,source)
    c.need(callable(authorize_local) and authorize_local(source) is True,"encoding local authority")
    native,_=prep.preseal(prepared,samples,prepared_sha,source,intent_sha,verify_intent=verify_intent)
    snapshot=c.load_snapshot(native);clock=obj["clock"]
    c.bounds(start,end,clock);c.need(end is not None,"encoding end required")
    raw,method=encode_pcm16(samples[start:end],clock["sample_rate_hz"],max_bytes=max_bytes)
    mapping=dict(format="audio-kg-native-wav-map/1",source_sha256=source["content_sha256"],
                 prepared_sha256=prepared_sha,source_pcm_sha256=obj["native"]["decoded_pcm_sha256"],
                 clock=clock,start_frame=start,end_frame=end,encoded_audio_sha256=pcm.digest(raw),
                 encoded_bytes=len(raw),encoded_frame_count=end-start,method=method)
    map_bytes=c.canonical(mapping)
    audio=dict(sha256=pcm.digest(raw),bytes=len(raw),start_frame=start,end_frame=end,mapping_sha256=pcm.digest(map_bytes))
    snap=c.snapshot(intent_sha,source["content_sha256"],clock,snapshot["recipe_sha256"],audio,
                    snapshot["evidence"],snapshot["unavailable"])
    return raw,map_bytes,snap

def verify(raw,mapping,snapshot,expected_snapshot_sha,prepared,samples,prepared_sha,source,intent_sha,
           *,authorize_local,verify_intent,max_bytes):
    c.need(c.pin(expected_snapshot_sha) and pcm.digest(snapshot)==expected_snapshot_sha,"encoded snapshot anchor")
    snap=c.load_snapshot(snapshot)
    c.need(pcm.digest(raw)==snap["audio"]["sha256"] and len(raw)==snap["audio"]["bytes"]
           and pcm.digest(mapping)==snap["audio"]["mapping_sha256"],"encoded audio drift")
    # Recreate exact expected bytes, not a geometry-only check. A caller may
    # later use externally anchored actual receipts to avoid this comparison.
    actual=make(prepared,samples,prepared_sha,source,intent_sha,snap["audio"]["start_frame"],
                snap["audio"]["end_frame"],authorize_local=authorize_local,verify_intent=verify_intent,max_bytes=max_bytes)
    c.need(actual==(raw,mapping,snapshot),"encoded source mapping drift")
    return snap
