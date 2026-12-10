import pathlib,tempfile,unittest
from unittest.mock import patch
from v02_r31_optional_route import execute,BUDGET,sha,canonical
from pipeline_v2_strategy import professional_candidate
def p(requested=True,role_bytes=None,budget=None):
    return professional_candidate(source_sha256="a"*64,parent_sha256="b"*64,role_receipt_sha256="c"*64,requested=requested,role_bytes=[100]*4 if role_bytes is None else role_bytes,budget=BUDGET if budget is None else budget)
class CandidateRouteTests(unittest.TestCase):
    def test_requested(self):self.assertEqual(p()["state"],"LOCAL_CANDIDATE")
    def test_disabled(self):self.assertEqual(p(False)["reason"],"NOT_REQUESTED")
    def test_missing(self):self.assertEqual(p(role_bytes=[])["reason"],"MISSING_ROLE_INPUT")
    def test_budget(self):self.assertEqual(p(budget=BUDGET|{"input_bytes":1})["reason"],"BUDGET_UNAVAILABLE")
    def test_pin(self):
        with patch("v02_r31_optional_route.plan",return_value=p()):
            with self.assertRaises(ValueError):execute(pathlib.Path("/tmp"),5,p(),expected_plan_sha256="f"*64,scratch_parent="/tmp")
    def test_worker_failure_cleanup(self):
        a=p()
        for status in ("TIMEOUT","NONZERO_EXIT","INVALID_OUTPUT"):
            with tempfile.TemporaryDirectory() as d,patch("v02_r31_optional_route.plan",return_value=a),patch("v02_r31_optional_route.run_json",return_value={"status":status,"payload":None}):
                q=execute(pathlib.Path("/tmp"),5,a,expected_plan_sha256=sha(canonical(a)),scratch_parent=d)
                self.assertEqual(q["state"],"NO_CHANGE");self.assertTrue(q["scratch_released"]);self.assertFalse(list(pathlib.Path(d).iterdir()))
    def test_bad_output_cleanup(self):
        a=p()
        with tempfile.TemporaryDirectory() as d,patch("v02_r31_optional_route.plan",return_value=a),patch("v02_r31_optional_route.run_json",return_value={"status":"DONE","payload":{"result_sha256":"f"*64}}):
            q=execute(pathlib.Path("/tmp"),5,a,expected_plan_sha256=sha(canonical(a)),scratch_parent=d)
            self.assertEqual(q["reason"],"OUTPUT_VERIFICATION_FAILED");self.assertFalse(list(pathlib.Path(d).iterdir()))
