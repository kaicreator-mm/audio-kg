"""P02 local prepared artifact adapter over existing P01 ledger.
No new execution authority or external transfer. The caller must resolve
current intent/recipe/source rights and enforce the actual stage budget.
"""
import json
import hashlib
import pipeline_v2_intent as p
import pipeline_v2_ledger as ledger
import pipeline_v2_prepare as prep
import pipeline_v2_pcm as pcm
import sap_v2_contract as c

def execute(db,root,path,data,expected_intent_sha,*,authorize_stage,authorize_source):
    plan=p.load_intent(data);source=plan["source"]
    def authorize(obj,stage,anchor):
        c.need(stage=="prepare" and callable(authorize_stage) and authorize_stage(obj,stage,anchor) is True,
               "prepare stage authority")
        actual=p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
        c.need(actual==source and callable(authorize_source) and authorize_source(actual) is True,
               "prepare source authority")
        return True
    def make():
        raw,x=prep.prepare(path,source,duration=plan["duration_profile"]["name"],authorize=authorize_source)
        a=pcm.digest(raw)
        shared=pcm.persist(root,raw,x,a,source)
        snap,mapping=prep.preseal(raw,x,a,source,expected_intent_sha,
                    verify_intent=lambda i,s,h:i==expected_intent_sha and s==source and h==a)
        return dict(format="audio-kg-v2-prepare-stage/1",prepared=json.loads(raw),
                    shared=json.loads(shared),snapshot=json.loads(snap),mapping=json.loads(mapping))
    def validate(payload):
        c.need(isinstance(payload,dict) and set(payload)=={"format","prepared","shared","snapshot","mapping"}
               and payload["format"]=="audio-kg-v2-prepare-stage/1","prepare stage payload")
        raw=c.canonical(payload["prepared"]);a=pcm.digest(raw);shared=c.canonical(payload["shared"])
        x=pcm.restore(root,shared,pcm.digest(shared),raw,a,source,path,authorize=authorize_source)
        snap,mapping=prep.preseal(raw,x,a,source,expected_intent_sha,
                    verify_intent=lambda i,s,h:i==expected_intent_sha and s==source and h==a)
        c.need(json.loads(snap)==payload["snapshot"] and json.loads(mapping)==payload["mapping"],
               "prepare stage snapshot drift")
        return True
    # Existing ledger checks the exact intent, recipe and prerequisite identity
    # and actual payload history. Cache hit still verifies actual PCM and source.
    return ledger.execute(db,data,"prepare",{},expected_intent_sha,
             verify_prior=lambda _:False,authorize=authorize,run=make,validate=validate)
