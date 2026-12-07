"""Detached, read-only P09 completed native arm recovery.
Externally anchored receipt plus current source authority, never a redispatch.
Incomplete or unknown execution is not silently made reusable.
"""
import pathlib,json
import sap
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_trial as trial
import pipeline_v2_trial_invoke as inv
import pipeline_v2_intent as intent
import p09_native_mix as native
import pipeline_v2_stem_assets as stems
import p09_delivery_controller as controller
import unified
from knowledge_consumption import integrity
P=pathlib.Path;sha=b.sha
STAGES=("prepare","mix_cpu","demucs","stem_cpu")

def recover(root,path,receipt,receipt_sha,*,authorize):
    root,path=P(root),P(path)
    c.need(c.pin(receipt_sha) and sha(receipt)==receipt_sha,"P09 recovery external receipt")
    z=json.loads(receipt);source_sha=z["source_sha256"];anchor=z["arm_sha256"]
    c.need(z["same_arm_all_stages"] is True and z["acceptedClaims"]==0 and len(z["terminal_sha256"])==4 and callable(authorize) and authorize(source_sha,anchor,receipt_sha) is True,"P09 recovery current authority")
    c.need(not root.is_symlink() and root.stat().st_mode&0o077==0,"P09 recovery private root")
    c.need(sap.safe(root,"aggregate-result.json").read_bytes()==receipt,"P09 recovery original receipt")
    def read(h):
        v=sap.safe(root,"objects/"+h).read_bytes();c.need(sha(v)==h,"P09 recovery object pin");return v
    db=sap.ro(root/"unified.sqlite")
    try:
        a=db.execute("SELECT body,head FROM sap_v2_trial_arm WHERE anchor=?",(anchor,)).fetchone()
        c.need(a is not None and sha(a[0])==anchor,"P09 recovery arm anchor")
        raw,head=a;arm=json.loads(raw);source=arm["source"]
        c.need(arm["format"]==b.AGGREGATE_FORMAT and source["content_sha256"]==source_sha and arm["budget"]==z["reserved"] and intent.source_identity(path,source_sha,source["source_ref"],source["group"])==source,"P09 recovery source and budget")
        b._arm(raw,anchor,path,read,lambda x:x==raw)
        rows=db.execute("SELECT identity,sequence,receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(anchor,)).fetchall()
        c.need(len(rows)==4,"P09 recovery incomplete arm")
        prev=None;payloads={};terms={};reserved=dict.fromkeys(b.KEYS,0)
        for i,(identity,seq,h,body,state,t) in enumerate(rows):
            c.need(state=="DONE" and t is not None,"P09 recovery unresolved terminal")
            r=json.loads(body);term=json.loads(t);stage=STAGES[i]
            c.need(seq==i+1 and sha(body)==h and r["sequence"]==seq and r["previous_sha256"]==prev and r["arm_sha256"]==anchor and r["identity_sha256"]==identity and r["stage"]==stage and r["recipe_sha256"]==z["recipes"][i] and sha(t)==z["terminal_sha256"][i] and term["state"]==term["requested_state"]=="DONE" and term["reservation_sha256"]==h and term["observed"]==z["observed"][i],"P09 recovery terminal chain")
            child=read(r["child_sha256"]);ch=trial.authorize(child,r["child_sha256"],path,read_blob=read,admit=lambda x:x==child)
            c.need(r["child_sha256"] in arm["children"] and ch["stage"]==stage and ch["recipe_sha256"]==r["recipe_sha256"] and ch["budget"]==r["reserved"] and all(term["observed"][k]<=r["reserved"][k] for k in b.KEYS),"P09 recovery reservation")
            for k in b.KEYS:reserved[k]+=r["reserved"][k]
            ev=json.loads(read(term["evidence_sha256"]))
            c.need(ev["identity"]==identity and ev["observed"]==term["observed"],"P09 recovery actual evidence")
            if stage=="demucs":
                p=z["aggregate"]["gpu"];manifest=read(p["asset_sha256"])
                c.need(p["arm_sha256"]==anchor and p["terminal_sha256"]==sha(t) and ev["stem_asset_sha256"]==sha(manifest) and ev["receipt_sha256"]==p["receipt_sha256"] and ev["handoff_sha256"]==p["handoff_sha256"],"P09 recovery GPU identity")
                m=json.loads(manifest)
                c.need(m["source_sha256"]==source_sha and m["clock"]==z["clock"],"P09 recovery GPU source")
                hand=stems.sap_handoff(manifest,p["asset_sha256"],root,authorize=lambda h,v:h==p["asset_sha256"] and v==m)
                c.need(hand==read(p["handoff_sha256"]),"P09 recovery actual stems")
                expected=sha(c.canonical(dict(arm_sha256=anchor,child_sha256=r["child_sha256"],recipe_sha256=r["recipe_sha256"],prepare_receipts=dict(payload=sha(c.canonical(payloads["prepare"])),terminal=sha(terms["prepare"])),source=source)))
                c.need(expected==identity,"P09 recovery GPU prerequisite")
                prepared=sap.safe(root,source["source_ref"]+".wav")
                c.need(c.file_sha(prepared)==p["prepared_sha256"],"P09 recovery GPU input bytes")
            else:
                p,inp=integrity.read(db,source_sha,inv.NAME,identity,unified.identity)
                integrity.check_history(db,source_sha,inv.NAME,identity,p,unified.identity)
                c.need(inp["arm_sha256"]==anchor and inp["source"]==source and inp["child_sha256"]==r["child_sha256"] and inp["recipe_sha256"]==r["recipe_sha256"] and ev["payload_sha256"]==integrity.digest(p),"P09 recovery actual payload")
                for pin in [inp["implementation_sha256"],*inp["evidence_sha256"],*inp["prerequisites"].values()]:read(pin)
                if stage=="prepare":c.need(not inp["prerequisites"],"P09 recovery prepare dependency")
                elif stage=="mix_cpu":
                    c.need(inp["prerequisites"]==dict(prepare_payload=sha(c.canonical(payloads["prepare"])),prepare_terminal=sha(terms["prepare"])),"P09 recovery mix dependency")
                    binding=read(z["binding_sha256"])
                    native.validate(stage,root/"pcm",path,source,inp["scope"],p,payloads["prepare"],binding,lambda x:x==source)
                elif stage=="stem_cpu":
                    g=payloads["demucs"]
                    c.need(inp["prerequisites"]==dict(gpu=sha(c.canonical(g)),gpu_terminal=sha(terms["demucs"]),manifest=g["asset_sha256"]) and p==z["aggregate"]["stem_cpu"],"P09 recovery stem dependency")
                    for k,v in p["artifacts"].items():
                        q=sap.safe(root/"stem-features",k);c.need(q.stat().st_size==v["bytes"] and c.file_sha(q)==v["sha256"],"P09 recovery stem feature bytes")
                    c.need(c.file_sha(root/"stem-features/recipe.json")==p["recipe_sha256"],"P09 recovery feature recipe")
                if stage=="prepare":native.restore(root/"pcm",path,source,p,z["clock"],lambda x:x==source)
            payloads[stage]=p;terms[stage]=t;prev=h
        c.need(prev==head and reserved==arm["budget"],"P09 recovery aggregate head/budget")
    finally:db.close()
    s=z["delivery"]["seal"];package=root/"delivery/published"/source_sha/s["build_id"]
    view=controller.open_native(root/"delivery",s,authorize=lambda a,bb,h:(a,bb,h)==(source_sha,s["build_id"],s["seal_sha256"]) and authorize(source_sha,anchor,receipt_sha) is True)
    db=sap.ro(root/"delivery/catalog.sqlite")
    try:
        import catalog
        hits=[x for x in catalog.lookup(db,"song_knowledge",limit=200) if (x["content_sha256"],x["build_id"])==(source_sha,s["build_id"])]
        c.need(len(hits)==z["delivery"]["knowledge_queries"] and all(catalog.resolve(db,source_sha,s["build_id"],x["part_id"])==package for x in hits),"P09 recovery catalog")
    finally:db.close()
    return dict(format="audio-kg-p09-detached-recovery/1",source_sha256=source_sha,arm_sha256=anchor,receipt_sha256=receipt_sha,terminal_sha256=z["terminal_sha256"],reservation_head=head,
        stage_states={k:"DONE" for k in STAGES},seal=s,knowledge_queries=len(hits),roles={k:v["status"] for k,v in view["roles"].items()},new_dispatches=0,acceptedClaims=0),payloads
