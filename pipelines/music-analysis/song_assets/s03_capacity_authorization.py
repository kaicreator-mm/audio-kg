"""Exact retained candidate capacity authorization; caller pins admission bytes."""
import json
import sap_v2_contract as c
from pipeline_v2_normalize import sha
class CapacityAuthorization:
    def __init__(self,raw,receipt,admission,expected_admission_sha,member):
        c.need(sha(admission)==expected_admission_sha,"admission pin")
        cfg=json.loads(admission);plan=json.loads(raw);r=json.loads(receipt)
        c.need(c.canonical(cfg)==admission and cfg["format"] in ("audio-kg-d03-successor-batch/1","audio-kg-d03-successor-batch/2") and cfg["acceptedClaims"]==0,"admission format")
        matches=[v for v in cfg["members"] if v["ordinal"]==member]
        c.need(len(matches)==1 and len({v["ordinal"] for v in cfg["members"]})==len(cfg["members"]),"admission membership")
        row=matches[0];source=plan["source_sha256"]
        c.need(row["limit"] in (512,1024) and r["parent"]["source_sha256"]==source and r["parent"]==row["parent"] and r["terminal_sha256"]==row["terminal_sha256"] and r["result_sha256"]==row["result_sha256"] and r["view_sha256"]==row["view_sha256"] and r["acceptedClaims"]==0,"source/producer/consumer binding")
        batch="E08" if cfg["format"]=="audio-kg-d03-successor-batch/1" else cfg["batch"]
        c.need(batch in ("E08","E09") and (cfg["format"]=="audio-kg-d03-successor-batch/1" or (batch=="E09" and r["format"]=="audio-kg-e09-d03-aggregate-candidate-receipt/1")),"batch capacity scope")
        obs=[v for v in plan["observations"] if v["method"] in ("E08-D03-RETAINED-AGGREGATE","E09-D03-RETAINED-AGGREGATE")]
        c.need(all(v["method"]==batch+"-D03-RETAINED-AGGREGATE" for v in obs),"mixed batch capacity")
        c.need(len(obs)==4 and {v["role"] for v in obs}=={"pitch","timbre","notes","activity"} and all(v["receipt_sha256"]==sha(receipt) and v["payload_sha256"]==r["assets"][v["role"]] for v in obs),"aggregate binding")
        self.raw=raw;self.source=source;self.plan_sha=sha(raw);self.receipt_sha=sha(receipt)
        self.policy=dict(limit=row["limit"],admission_sha256=expected_admission_sha,binding_sha256=sha(c.canonical([row,self.plan_sha,self.receipt_sha])))
    def __call__(self,raw):return raw==self.raw
    def capacity_scope(self,source,plan_sha,receipts):
        c.need(source==self.source and plan_sha==self.plan_sha and receipts=={self.receipt_sha},"capacity scope drift")
        return dict(self.policy)
