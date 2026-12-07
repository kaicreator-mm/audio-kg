"""Historical V01 phase gate: corrected receipts before original-arm mix.
This module runs with the original worker overlay and the separate new controllers.
Caller authenticates the exact runtime admission and owns the exclusive lock.
"""
import pathlib,json
import sap,unified
import sap_v2_contract as c
import pipeline_v2_trial_invoke as inv
from knowledge_consumption import integrity
import v01_corrected_execution as gate
import v01_historical_mix as old
import v01_continuation as cont
import v01_cpu_control as v
P=pathlib.Path
def corrected_readback(root,p,raw):
    c.need(sap.safe(root,"runtime-admission.json").read_bytes()==raw,"V01 corrected admission drift")
    rr=sap.safe(root,"batch-result.json");result=sap.read_json(rr)
    c.need(result["actual_calls"]==result["cache_reopen_hits"]==6 and result["scope"]=="THREE_V01_CORRECTED_CPU_ONLY" and result["acceptedClaims"]==0 and all(result[k]==0 for k in ("gpu_calls","asr_calls","provider_calls")),"V01 corrected result")
    expected={a["source_sha256"]:a for a in p["corrected_plan"]["arms"]}
    c.need(len(result["rows"])==len(expected)==3 and {x["source_sha256"] for x in result["rows"]}==set(expected),"V01 corrected membership")
    db=sap.ro(root/"unified.sqlite")
    try:
        c.need(db.execute("PRAGMA integrity_check").fetchone()==("ok",) and db.execute("SELECT state,count(*) FROM sap_v2_trial_reservation GROUP BY state").fetchall()==[("DONE",6)],"V01 corrected ledger")
        for row in result["rows"]:
            s=row["source_sha256"];a=expected[s];c.need(row["arm_sha256"]==a["arm_sha256"],"V01 corrected arm")
            records=db.execute("SELECT receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(a["arm_sha256"],)).fetchall()
            c.need(len(records)==2,"V01 corrected stages")
            prev=None
            for i,stage in enumerate(("prepare","mix_cpu")):
                rh,body,state,t=records[i];z=json.loads(body);term=json.loads(t)
                c.need(state=="DONE" and sap.digest(body)==rh and z["previous_sha256"]==prev and z["child_sha256"]==a["children"][stage] and term["reservation_sha256"]==rh and sap.digest(t)==row["terminal_sha256"][i],"V01 corrected terminal")
                ev=sap.safe(root,"objects/"+term["evidence_sha256"]).read_bytes();c.need(sap.digest(ev)==term["evidence_sha256"] and json.loads(ev)["observed"]==term["observed"],"V01 corrected evidence")
                payload,inp=integrity.read(db,s,inv.NAME,z["identity_sha256"],unified.identity);integrity.check_history(db,s,inv.NAME,z["identity_sha256"],payload,unified.identity)
                c.need(inp["child_sha256"]==a["children"][stage] and json.loads(ev)["payload_sha256"]==integrity.digest(payload),"V01 corrected payload")
                prev=rh
            seal=row["seal"];pkg=root/("delivery-"+s)/"published"/s/seal["build_id"]
            c.need(sap.verify(pkg,expected_seal=seal["seal_sha256"])==seal["build_id"],"V01 corrected sealed SAP")
    finally:db.close()
    return sap.file_sha(rr)
def execute(w,corrected_root,target,controller_head,controller_assets,raw,verify):
    p=gate.load(w);gate.admit(raw,p,controller_head,controller_assets,verify)
    z=v.load(w);hist=cont.prior(w,z);c.need(hist==p["history"],"V01 original history drift")
    pin=corrected_readback(corrected_root,p,raw)
    root=w/"v01-cpu-batch-242-884e7f00";plan=sap.read_json(w/"v01-cpu-freeze-242-884e7f00/frozen-plan.private.json");a=plan["arms"][0];path=P(z["fresh"][0]["input_locator"])
    c.need(a["arm_sha256"]==p["old_mix"]["arm_sha256"] and a["children"]["mix_cpu"]==p["old_mix"]["child_sha256"],"V01 original exact mix")
    c.need(target.parent.resolve()==w.resolve() and not target.exists(),"V01 old delivery root")
    snapshot=corrected_root/"original-ledger-before-mix.sqlite";gate.write_private(snapshot,(root/"unified.sqlite").read_bytes())
    c.need(sap.file_sha(snapshot)==cont.OLD_LEDGER,"V01 original ledger snapshot")
    return old.execute(root,path,a,plan,cont.OLD_LEDGER,cont.DONE,target,cont.OLD_HEAD,lambda:verify(raw) is True and sap.file_sha(corrected_root/"batch-result.json")==pin)
