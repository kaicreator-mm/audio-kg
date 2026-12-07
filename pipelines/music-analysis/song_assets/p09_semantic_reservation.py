"""P09 /4 local reservation adapter for a verified P06 manual request.

No transport, provider execution, or right grant. The caller owns current
source/recipe/permission authority and authenticates the actual prepare
terminal against the prepared PCM. Only a newly created reservation may
be handed to an independently authorized dispatcher.
"""
import json
import sap_v2_contract as c
import pipeline_v2_trial as trial
import pipeline_v2_trial_budget as budget
import pipeline_v2_semantic_manual as manual

def bind(db,arm,anchor,child,child_sha,bundle,request_sha,*request_args,
         read_blob,admit_arm,admit_child,verify_prepare,**request_opts):
    path=request_args[0]
    a=budget._arm(arm,anchor,path,read_blob,admit_arm)
    c.need(a["format"]==budget.OPTIONAL_FORMAT,"P09 semantic arm format")
    ch=trial.authorize(child,child_sha,path,read_blob=read_blob,admit=admit_child)
    c.need(ch["stage"]=="semantic" and ch["source"]==a["source"],"P09 semantic child scope")
    pre=manual.verify_request(bundle,request_sha,*request_args,**request_opts)
    prepared_sha=request_args[5]
    c.need(pre["source_sha256"]==ch["source"]["content_sha256"] and pre["recipe_sha256"]==ch["recipe_sha256"],"P09 semantic recipe/source binding")
    limit=ch["budget"]
    c.need(limit["provider_calls"]==pre["limits"]["calls"]==1 and limit["wall_seconds"]>=pre["limits"]["timeout_seconds"] and limit["output_bytes"]>=pre["limits"]["response_bytes"],"P09 semantic child budget")
    rows=db.execute("SELECT identity,receipt,body,terminal FROM sap_v2_trial_reservation WHERE arm=? AND state='DONE'",(anchor,)).fetchall()
    prepares=[(i,h,t) for i,h,r,t in rows if json.loads(r)["stage"]=="prepare"]
    c.need(len(prepares)==1,"P09 semantic prepare terminal")
    ident,receipt,terminal=prepares[0]
    c.need(callable(verify_prepare) and verify_prepare(ident,receipt,terminal,prepared_sha) is True,"P09 semantic actual prepare authority")
    binding=dict(format="audio-kg-p09-semantic-reservation-input/1",arm_sha256=anchor,child_sha256=child_sha,
        source_sha256=pre["source_sha256"],prepared_sha256=prepared_sha,prepare_terminal_sha256=budget.sha(terminal),
        prepare_reservation_sha256=receipt,request_sha256=request_sha,preflight_sha256=budget.sha(bundle["preflight"]),
        permission_sha256=pre["permission_sha256"],recipe_sha256=pre["recipe_sha256"],decision_sha256=pre["decision_sha256"])
    return binding

def reserve(db,arm,anchor,child,child_sha,expected_head,bundle,request_sha,*request_args,
            read_blob,admit_arm,admit_child,admit_attempt,verify_prepare,**request_opts):
    path=request_args[0]
    binding=bind(db,arm,anchor,child,child_sha,bundle,request_sha,*request_args,
        read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child,verify_prepare=verify_prepare,**request_opts)
    identity=budget.sha(c.canonical(binding))
    if db.execute("SELECT 1 FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(anchor,identity)).fetchone() is None:
        from p09_stage_major_admission import require_ready
        require_ready(db,arm,anchor,path,child,expected_head,read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child)
    def authorize(raw):
        q=json.loads(raw)
        return q["identity_sha256"]==identity and q["arm_sha256"]==anchor and q["child_sha256"]==child_sha and q["recipe_sha256"]==binding["recipe_sha256"]
    reservation,new=budget.reserve(db,arm,anchor,path,child,child_sha,identity,expected_head,
        read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child,admit_attempt=admit_attempt,admit_semantic=authorize)
    return binding,reservation,new
