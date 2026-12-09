import unittest
from v02_r2_canary_successor import prepare_single
class Single(unittest.TestCase):
    def test_permission_denied_before_source(self):
        with self.assertRaisesRegex(ValueError,"current import authority"):
            prepare_single(parent="/not-read",parent_seal="x",source="/not-read",native=None,candidate={},public={},private_alias={},new_raw=b"",terminal_raw=b"",permission_raw=b"{}",permission_sha256="0"*64,authorize=lambda *_:False,producer=b"{}")
