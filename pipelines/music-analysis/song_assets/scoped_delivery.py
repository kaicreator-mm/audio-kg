"""Scoped delivery archive for R04/P05 consumption, no publishing or production grant."""
import json
import sap_v2_contract as c
import scoped_adaptation as a
from pipeline_v2_qualification import pinned_object

def make(binding,recipe,observation,receipt,*,handoff=None,manifest=None,authorize):
    blobs=dict(binding=binding,recipe=recipe,observation=observation,receipt=receipt)
    if handoff is not None:blobs["handoff"]=handoff
    if manifest is not None:blobs["stem_manifest"]=manifest
    payload=c.canonical(dict(format="audio-kg-scoped-delivery/1",objects={k:dict(sha256=a.digest(v),json_utf8=v.decode("utf-8")) for k,v in blobs.items()}))
    verify(payload,a.digest(payload),authorize=authorize)
    return payload

def verify(raw,anchor,*,authorize):
    obj=pinned_object(raw,anchor)
    c.need(obj["format"]=="audio-kg-scoped-delivery/1" and set(obj)=={"format","objects"},"delivery format")
    d=obj["objects"];c.need(set(d) in ({"binding","recipe","observation","receipt"},{"binding","recipe","observation","receipt","handoff","stem_manifest"}),"delivery coverage")
    blobs={}
    for k,v in d.items():
        c.need(set(v)=={"sha256","json_utf8"},"delivery object")
        b=v["json_utf8"].encode("utf-8")
        pinned_object(b,v["sha256"]);blobs[k]=b
    r=json.loads(blobs["receipt"])
    c.need(callable(authorize) and authorize(anchor,r) is True,"delivery current authority")
    recipe=a.recipe(r["stage"],blobs["binding"],d["binding"]["sha256"],authorize=lambda _:True)
    c.need(recipe==blobs["recipe"],"delivery recipe drift")
    hand=blobs.get("handoff")
    got=a.receipt(recipe,d["recipe"]["sha256"],blobs["observation"],d["observation"]["sha256"],
                  handoff=hand,handoff_sha=a.digest(hand) if hand is not None else None,authorize=lambda _:True)
    c.need(got==blobs["receipt"],"delivery receipt drift")
    if r["stage"]=="demucs":
        m=json.loads(blobs["stem_manifest"]);h=json.loads(hand)
        c.need(m["format"]=="audio-kg-v2-local-stem-assets/1" and m["observation_sha256"]==d["observation"]["sha256"]
               and h["stem_asset_sha256"]==d["stem_manifest"]["sha256"] and m["source_sha256"]==r["source_sha256"]
               and m["clock"]==r["clock"] and m["acceptedClaims"]==0,"delivery stem manifest linkage")
    else:c.need(hand is None,"delivery unexpected handoff")
    return blobs
