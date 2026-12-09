import unittest,json
from v02_r2_feedback_cards import *
class Feedback(unittest.TestCase):
    def test_exact_legacy_reject(self):
        with self.assertRaisesRegex(ValueError,"exact legacy pins"):
            legacy_cards(response_raw=b"{}",legacy_schema=b"{}",manifest_raw=b"{}",evidence_raw=b"{}",timeline_raw=b"{}",catalog={})
    def test_policy_no_forced_coverage(self):
        self.assertEqual(len(POLICIES),6)
        self.assertIn("Reject forced >=75%",POLICIES[0][-1])
        self.assertIn("not semantic findings",POLICIES[4][-1])
        self.assertIn("unobserved tail remains",POLICIES[5][-1])
    def test_interval(self):
        c={"sample_rate_hz":1000,"frame_count":2500}
        self.assertEqual(interval(c,[0.1,2.5]),[100,2500])
        self.assertIsNone(interval(c,None))
        with self.assertRaises(ValueError):interval(c,[0,3])
    def test_exact_route(self):
        row={"id":"cap","source_locator":"module.py","qualification":"LIMITED","dispatch_authorized":False}
        cat={"capabilities":{"cap":row}}
        self.assertEqual(route(cat,["cap"])[0]["id"],"cap")
        with self.assertRaises(ValueError):route(cat,["CAP"])
    def response(self):
        clock={"kind":"DECODED_SOURCE_FRAME","interval_semantics":"HALF_OPEN","frame_count":1500,"sample_rate_hz":1000,"source_channels":2}
        groups={k:{"status":"NOT_ASSESSED","items":[],"reason":"fixture"} for k in MODULES}
        item={"id":"feedback","target":"cap","issue":"candidate","evidence_ids":[],"interval_s":None,"proposal":"compare","priority":"P0","test":"fixture","finding_ids":[],"limitations":["unverified"]}
        groups["AlgorithmFeedback"]={"status":"CANDIDATE","items":[item],"reason":None}
        z={"format":"audio-kg-gemini-semantic-exchange/2","pilot_id":"t","source_sha256":"a"*64,"request_sha256":"b"*64,"status":"BLOCKED_SOURCE_ACCESS",
           "access":{"audio":"NOT_ACCESSED","analyzed_intervals_s":[],"files_read":[],"limitations":["no audio"]},"model_reported":None,
           "language":{"language":None,"confidence":"UNASSESSED","notes":""},"dimensions":{},"sections":[],"lyrics":[],"adaptation":[],"candidate_relations":[],"conflicts":[],"feedback":groups,
           "quality":{"independent_accuracy":"NOT_ASSESSED","rights":"UNKNOWN","acceptedClaims":0,"limitations":[]}}
        return z,clock
    def test_typed_unresolved(self):
        z,c=self.response();raw=canonical(z);kw=dict(source_sha="a"*64,task_id="t",request_sha="b"*64,clock=c,evidence_ids=[],max_bytes=131072)
        x=typed_cards(raw=raw,response_sha256=sha(raw),catalog={"capabilities":{}},**kw)
        self.assertEqual(x["cards"][0]["disposition"],"UNRESOLVED_TARGET")
        self.assertEqual(x["cards"][0]["priority"],"UNTRIAGED")
        self.assertFalse(x["dispatch_authorized"])
        z["feedback"]["AlgorithmFeedback"]["items"][0]["target"]="B04";raw=canonical(z)
        x=typed_cards(raw=raw,response_sha256=sha(raw),catalog={"capabilities":{}},**kw)
        self.assertEqual(x["cards"][0]["interface_targets"],["B04"])
        self.assertEqual(x["cards"][0]["adoption"],"NOT_AUTHORIZED")
