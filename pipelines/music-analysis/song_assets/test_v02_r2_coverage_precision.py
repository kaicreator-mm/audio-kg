import unittest,copy
from v02_r2_coverage_precision import endpoint,derive_partial,canonical,sha
from v02_r2_semantic_exchange import clock_duration
class Precision(unittest.TestCase):
    def test_actual_clocks(self):
        for n,r in ((5869568,44100),(10531584,44100),(10409472,44100),(13760640,48000),(16349184,48000)):
            c={"kind":"DECODED_SOURCE_FRAME","interval_semantics":"HALF_OPEN","frame_count":n,"sample_rate_hz":r,"source_channels":2}
            e=endpoint(c);self.assertEqual(round(e["full_interval_s"][1]*r),n)
            self.assertEqual(e["coverage"],"SELF_REPORTED_ONLY")
    def test_unsupported_precision(self):
        c={"kind":"DECODED_SOURCE_FRAME","interval_semantics":"HALF_OPEN","frame_count":1,"sample_rate_hz":3000000,"source_channels":2}
        with self.assertRaises(ValueError):endpoint(c)
    def test_pin_before_parse(self):
        with self.assertRaisesRegex(ValueError,"original receipt pins"):
            derive_partial({}, {},b"bad",expected_raw_sha256="0"*64,expected_candidate_sha256="0"*64,terminal_raw=b"bad",expected_terminal_sha256="0"*64)
