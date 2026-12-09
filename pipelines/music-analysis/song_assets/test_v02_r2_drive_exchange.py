import copy,json,tempfile,unittest,pathlib,hashlib
from v02_r2_drive_exchange import *
from test_v02_r2_prompt_compiler import Compiler
from test_v02_r2_drive_admission import Admission
from v02_r2_prompt_compiler import compile_prompt
from v02_r2_semantic_exchange import MODULES
class Exchange(unittest.TestCase):
    def setup_case(self,td,availability="UNVERIFIED",instrumental=None):
        p=Compiler().pack();pin=sha(canonical(p["index"]))
        b=compile_prompt(p,expected_index_sha256=pin,task_id="test",audio_availability=availability,instrumental_receipt=instrumental)
        c,f=bind_request(p,b,expected_compiled_sha256=sha(canonical(b["request"])),expected_index_sha256=pin)
        obs={k:{"id":"file-"+str(n),"name":k,"parents":["folder"],"bytes":len(v),"sha256":sha(v),"md5":hashlib.md5(v).hexdigest()} for n,(k,v) in enumerate(f.items())}
        tr=transport_readback(c,f,obs,folder_id="folder")
        plan=Admission().plan();plan["members"][0]["source"]["sha256"]=c["source_sha256"]
        plan["attempts"][0].update(compiled_sha256=c["compiled_sha256"],candidate_sha256=sha(canonical(c)),transport_sha256=sha(canonical(tr)))
        raw=canonical(plan);pin=sha(raw)
        receipt={"format":"audio-kg-r2-batch-permission/1","plan_sha256":pin,"status":"APPROVED_CURRENT",
          "purpose":plan["purpose"],"channel":plan["channel"],"authority_ref":"SYNTHETIC_FIXTURE_ONLY","retention":plan["retention"],
          "cost_policy":plan["cost_policy"],"max_attempts":plan["max_attempts"],"training":False,"publication":False,"canonical_import":False}
        rr=canonical(receipt);root=pathlib.Path(td);durable.atomic(root/"ledger.json",{"format":"audio-kg-r2-web-attempt-ledger/1","plan_sha256":pin,"rows":[]})
        obs_source=Admission().observed(1);obs_source["sha256"]=c["source_sha256"]
        args=dict(candidate=c,transport=tr,plan_raw=raw,plan_sha256=pin,permission_sha256=sha(rr),resolve_permission=lambda _:rr,observed_sources={1:obs_source},attempt_id="p1",phase="CANARY")
        return c,json.loads(b["files"]["11_EVIDENCE_INVENTORY.json"]),args,obs,f
    def observed_return(self,raw,oid="returned"):
        return {"id":oid,"name":"GEMINI_RESULT.json","parents":["folder"],"bytes":len(raw),"sha256":sha(raw),"md5":hashlib.md5(raw).hexdigest()}
    def blocked(self,c):
        a=c["anchor"];return {"format":"audio-kg-gemini-semantic-exchange/2","pilot_id":a["task_id"],"source_sha256":a["source_sha256"],"request_sha256":c["request_sha256"],"status":"BLOCKED_SOURCE_ACCESS",
        "access":{"audio":"NOT_ACCESSED","analyzed_intervals_s":[],"files_read":[],"limitations":["no audio"]},"model_reported":None,
        "language":{"language":None,"confidence":"UNASSESSED","notes":""},"dimensions":{},"sections":[],"lyrics":[],"adaptation":[],"candidate_relations":[],"conflicts":[],
        "feedback":{k:{"status":"NOT_ASSESSED","items":[],"reason":"no audio"} for k in MODULES},"quality":{"independent_accuracy":"NOT_ASSESSED","rights":"UNKNOWN","acceptedClaims":0,"limitations":[]}}
    def test_reserve_return_duplicate_late(self):
        with tempfile.TemporaryDirectory() as td:
            c,inv,args,_,_=self.setup_case(td);root=pathlib.Path(td)
            reserve(root,**args)
            with self.assertRaises(ValueError):reserve(root,**args)
            raw=canonical(self.blocked(c));kw=dict(candidate=c,inventory=inv,plan_sha256=args["plan_sha256"],attempt_id="p1")
            r=record_return(root,**kw,raw=raw,response_sha256=sha(raw),observed_return=self.observed_return(raw))
            self.assertEqual(r["disposition"],"CANDIDATE_ONLY")
            self.assertEqual(record_return(root,**kw,raw=raw,response_sha256=sha(raw),observed_return=self.observed_return(raw))["disposition"],"DUPLICATE_ISOLATED")
            late=raw+b" ";self.assertEqual(record_return(root,**kw,raw=late,response_sha256=sha(late),observed_return=self.observed_return(late))["disposition"],"LATE_ISOLATED")
            self.assertEqual(len(ledger_state(root,args["plan_sha256"])["rows"]),1)
            self.assertEqual(ledger_state(root,args["plan_sha256"])["rows"][0]["state"],"BLOCKED_AFTER_START")
    def test_drive_drift(self):
        with tempfile.TemporaryDirectory() as td:
            c,_,_,obs,f=self.setup_case(td)
            for field,val in (("parents",["other"]),("sha256","f"*64),("bytes",1),("name","wrong")):
                bad=copy.deepcopy(obs);bad["12_PROMPT.txt"][field]=val
                with self.assertRaises(ValueError):transport_readback(c,f,bad,folder_id="folder")
    def test_permission_lease(self):
        with tempfile.TemporaryDirectory() as td:
            c,_,a,_,_=self.setup_case(td)
            with durable.lease(pathlib.Path(td)):
                with self.assertRaises(ValueError):reserve(td,**a)
            with self.assertRaises(ValueError):reserve(td,**dict(a,resolve_permission=lambda _:b"{}"))
            self.assertFalse(ledger_state(pathlib.Path(td),a["plan_sha256"])["rows"])
    def test_unavailable_conflict(self):
        with tempfile.TemporaryDirectory() as td:
            c,_,a,_,_=self.setup_case(td,"UNAVAILABLE")
            with self.assertRaises(ValueError):reserve(td,**a)
            self.assertEqual(condition_gate(c["anchor"],{"status":"COMPLETE_CANDIDATE"}),"QUARANTINE_AUDIO_CONDITION_CONFLICT")
    def test_instrumental_conflict(self):
        with tempfile.TemporaryDirectory() as td:
            c,_,_,_,_=self.setup_case(td,instrumental={"source_sha256":"a"*64,"state":"VERIFIED_INSTRUMENTAL","observation_sha256":"d"*64})
            z={"status":"PARTIAL_CANDIDATE","lyrics":[{}],"dimensions":{}}
            self.assertEqual(condition_gate(c["anchor"],z),"QUARANTINE_INSTRUMENTAL_CONFLICT")
    def test_invalid_return_charged(self):
        with tempfile.TemporaryDirectory() as td:
            c,inv,a,_,_=self.setup_case(td);reserve(td,**a)
            raw=b"{}";q=record_return(td,candidate=c,inventory=inv,plan_sha256=a["plan_sha256"],attempt_id="p1",raw=raw,response_sha256=sha(raw),observed_return=self.observed_return(raw))
            self.assertEqual(q["disposition"],"QUARANTINE_INVALID_RETURN")
            self.assertEqual(ledger_state(pathlib.Path(td),a["plan_sha256"])["rows"][0]["state"],"FAILED")
    def test_timeout_late(self):
        with tempfile.TemporaryDirectory() as td:
            c,inv,a,_,_=self.setup_case(td);reserve(td,**a)
            close_attempt(td,plan_sha256=a["plan_sha256"],attempt_id="p1",state="TIMEOUT",reason="fixture deadline")
            raw=canonical(self.blocked(c));kw=dict(candidate=c,inventory=inv,plan_sha256=a["plan_sha256"],attempt_id="p1",raw=raw,response_sha256=sha(raw),observed_return=self.observed_return(raw))
            self.assertEqual(record_return(td,**kw)["disposition"],"LATE_ISOLATED")
            self.assertEqual(ledger_state(pathlib.Path(td),a["plan_sha256"])["rows"][0]["state"],"TIMEOUT")
    def test_first_marker_crash_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            c,inv,a,_,_=self.setup_case(td);reserve(td,**a);root=pathlib.Path(td)
            raw=canonical(self.blocked(c));kw=dict(candidate=c,inventory=inv,plan_sha256=a["plan_sha256"],attempt_id="p1")
            folder=root/"returns";folder.mkdir(mode=0o700)
            durable.atomic(folder/(sha(canonical([a["plan_sha256"],"p1"]))+".first"),{"response_sha256":sha(raw),"drive_id":"returned"})
            other=raw+b" "
            self.assertEqual(record_return(td,**kw,raw=other,response_sha256=sha(other),observed_return=self.observed_return(other))["disposition"],"LATE_ISOLATED")
            self.assertEqual(ledger_state(root,a["plan_sha256"])["rows"][0]["state"],"IN_FLIGHT")
            self.assertEqual(record_return(td,**kw,raw=raw,response_sha256=sha(raw),observed_return=self.observed_return(raw))["disposition"],"CANDIDATE_ONLY")
    def test_return_metadata_drift(self):
        with tempfile.TemporaryDirectory() as td:
            c,inv,a,_,_=self.setup_case(td);reserve(td,**a)
            raw=canonical(self.blocked(c));bad=self.observed_return(raw);bad["parents"]=["wrong"]
            with self.assertRaisesRegex(ValueError,"response Drive folder/name"):
                record_return(td,candidate=c,inventory=inv,plan_sha256=a["plan_sha256"],attempt_id="p1",raw=raw,response_sha256=sha(raw),observed_return=bad)
