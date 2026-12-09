import unittest
from v02_r2_adaptive_routes import execute,canonical,sha
class Routes(unittest.TestCase):
    def test_no_change_does_not_open_pcm(self):
        b={"source_sha256":"s","pcm_sha256":"p","clock":{},"one_second_windows":[]}
        p={"format":"audio-kg-r2-adaptive-route/1","dispatch_authorized":False,"source_sha256":"s","pcm_sha256":"p","clock":{},"baseline_sha256":sha(canonical(b)),"state":"NO_CHANGE","reason":"NO_QUALIFIED_REQUEST","fallback":"RETAIN_ORIGINAL_EVIDENCE"}
        self.assertEqual(execute(p,b,"/not-read",expected_plan_sha256=sha(canonical(p)))["state"],"NO_CHANGE")
    def test_bad_plan_before_pcm(self):
        with self.assertRaisesRegex(ValueError,"plan pin"):execute({},{},"/not-read",expected_plan_sha256="0"*64)
