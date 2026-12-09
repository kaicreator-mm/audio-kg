import unittest
from v02_r2_integrated_policy import compose,policy,pre_dispatch_route
class Integrated(unittest.TestCase):
    def test_pin_before_read(self):
        with self.assertRaisesRegex(ValueError,"exact composition pins"):
            compose({"index":{}},{},{},{},{},expected_index_sha256="0"*64,expected_diagnostic_sha256="0"*64,expected_route_sha256="0"*64,expected_route_result_sha256="0"*64,task_id="test")
    def test_incomplete_policy(self):
        with self.assertRaisesRegex(ValueError,"five exact replays"):policy([])
    def test_denominator(self):
        rows=[{"ordinal":n,"fixture_pass":True,"negative_pass":3,"original_state":"SUCCESS"} for n in (4,1,15,8,5)]
        with self.assertRaisesRegex(ValueError,"original denominator"):policy(rows)
    def test_pre_dispatch_pin(self):
        with self.assertRaisesRegex(ValueError,"pre-dispatch pack pin"):
            pre_dispatch_route({"index":{}},expected_index_sha256="0"*64)
