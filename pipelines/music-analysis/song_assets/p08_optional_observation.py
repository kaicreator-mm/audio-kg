"""Optional source-bound local decoder candidates, never lyric truth.

No provider/model invocation. An owning resolver verifies original clip/PCM,
recipe, authority and exact clip-to-native mapping before candidate projection.
Missing optional input stays missing, not evidence of no singing.
"""
import json,re
import sap_v2_contract as c
from pipeline_v2_normalize import sha

def project(raw,anchor,source,clock,*,verify):
    if raw is None:
        c.need(anchor is None,"P08 optional missing anchor")
        return None
    c.need(sha(raw)==anchor,"P08 optional input pin");z=json.loads(raw)
    c.need(c.canonical(z)==raw and set(z)=={"format","source_sha256","clock","clip_sha256","pcm_sha256","mapping_sha256","receipt_sha256","recipe_sha256","method","granularity","clip_interval","segments","acceptedClaims"},"P08 optional fields")
    c.clock_check(clock)
    c.need(z["format"]=="audio-kg-p08-local-observation/1" and z["source_sha256"]==source and z["clock"]==clock and z["acceptedClaims"]==0
           and all(c.pin(z[k]) for k in ("clip_sha256","pcm_sha256","mapping_sha256","receipt_sha256","recipe_sha256"))
           and isinstance(z["method"],str) and bool(re.fullmatch("[a-zA-Z0-9._-]{1,48}",z["method"]))
           and z["granularity"] in ("INPUT_CHUNK","DECODER_SEGMENT"),"P08 optional source/granularity")
    lo,hi=z["clip_interval"];c.bounds(lo,hi,clock);c.need(hi is not None,"P08 optional bounded clip")
    c.need(callable(verify) and verify(raw) is True,"P08 optional mapping authority")
    seg=z["segments"];c.need(isinstance(seg,list) and len(seg)<=1024,"P08 optional count")
    c.need(z["granularity"]!="INPUT_CHUNK" or len(seg)<=1,"P08 chunk cardinality")
    events=[]
    for i,x in enumerate(seg):
        c.need(set(x)=={"interval","text","language","state"} and x["state"] in ("TEXT","NO_TEXT","ABSTAINED"),"P08 optional segment state")
        a,b=x["interval"];c.bounds(a,b,clock)
        c.need(b is not None and lo<=a<b<=hi and (z["granularity"]!="INPUT_CHUNK" or (a,b)==(lo,hi)),"P08 optional segment bounds")
        text=x["text"];c.need(x["language"] is None or isinstance(x["language"],str) and bool(x["language"].strip()),"P08 optional language")
        c.need((x["state"]=="TEXT" and isinstance(text,str) and bool(text.strip()) and len(text)<=16384) or (x["state"]!="TEXT" and text is None),"P08 optional text")
        events.append(dict(record_type="event",id="p07-"+anchor[:24]+"-"+str(i),track="mix",kind="lyric",
            start_frame=a,end_frame=b,state="CANDIDATE" if x["state"]=="TEXT" else "AMBIGUOUS",provenance_id="p07-"+anchor[:24],
            value=dict(text=text,language=x["language"],granularity="CHUNK",alignment=z["granularity"],text_state="TEXT" if x["state"]=="TEXT" else "UNANNOTATED"),
            quality_flags=["NO_INDEPENDENT_REFERENCE"]+(["ABSTAINED"] if x["state"]!="TEXT" else [])))
    return c.canonical(dict(format="audio-kg-p08-local-projection/1",source_sha256=source,clock=clock,
        input_sha256=anchor,receipt_sha256=z["receipt_sha256"],mapping_sha256=z["mapping_sha256"],recipe_sha256=z["recipe_sha256"],
        status="PARTIAL",audio_access="LOCAL_RETAINED_ONLY",acceptedClaims=0)),b"".join(c.canonical(x)+b"\n" for x in events)
