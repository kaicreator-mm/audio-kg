import unittest,copy
from v02_r2_evolution_controller import propose_targets,challenger,local_pair,canonical,sha
from test_v02_r2_prompt_compiler import Compiler
class Evolution(unittest.TestCase):
    def fixture(self):
        p=Compiler().pack()
        import json
        a=json.loads(p["files"]["06_MEASURED_ACOUSTICS.json"])
        a.update(channel_correlation=0.5,samples_at_or_above_full_scale=0,trailing_quiet={},last_partial_window=a["one_second_windows"][-1])
        p["files"]["06_MEASURED_ACOUSTICS.json"]=canonical(a)
        k=json.loads(p["files"]["07_KNOWLEDGE_CONTEXT.json"]);k["supplement_pins"]["acoustics_sha256"]=sha(canonical(a))
        p["files"]["07_KNOWLEDGE_CONTEXT.json"]=canonical(k)
        p["index"]["files"]=[{"name":k,"bytes":len(v),"sha256":sha(v)} for k,v in sorted(p["files"].items())]
        return p,{"capabilities":{"R82-EVAL-TEST-1":{}}}
    def test_route(self):
        c={"capabilities":{"R82-EVAL-TEST-1":{}}}
        self.assertEqual(propose_targets("R82-EVAL-TEST-1",c)["state"],"EXACT_CANDIDATE")
        self.assertEqual(propose_targets("test R82-EVAL-TEST-1",c)["ids"],["R82-EVAL-TEST-1"])
        self.assertEqual(propose_targets("test R82-EVAL-UNKNOWN-1",c)["state"],"UNRESOLVED_TARGET")
        self.assertEqual(propose_targets("F0 gate",c)["ids"],[])
    def test_challenger(self):
        p,c=self.fixture();orig=copy.deepcopy(p)
        b,z,r=challenger(p,c,expected_index_sha256=sha(canonical(p["index"])),task_id="test")
        self.assertEqual(p,orig);self.assertEqual(len(r),6)
        self.assertNotEqual(b["request"]["request_sha256"],z["request"]["request_sha256"])
        self.assertIn("MOTIF",z["files"]["12_PROMPT.txt"].decode())
        self.assertFalse(z["request"]["dispatch_authorized"])
    def test_bad_plan(self):
        p,c=self.fixture()
        with self.assertRaisesRegex(ValueError,"preregistration pin"):local_pair(p,c,{},expected_plan_sha256="0"*64,task_id="test")
