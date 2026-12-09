import unittest
from v02_r2_semantic_successor import scope,rows,prepare
from v02_r2_semantic_exchange import MODULES
class Successor(unittest.TestCase):
    def test_native(self):
        c={"sample_rate_hz":1000,"frame_count":2000}
        self.assertEqual(scope(c,{"interval_s":[0.1,1.5]}),[100,1500])
        self.assertIsNone(scope(c,{}))
        with self.assertRaises(ValueError):scope(c,{"interval_s":[0,3]})
    def test_rows(self):
        z={"dimensions":{"composition":{"findings":[{"id":"x"}]}},"sections":[{}],"lyrics":[],"adaptation":[],"candidate_relations":[],"conflicts":[],"feedback":{k:{"items":[]} for k in MODULES}}
        self.assertEqual([x[:2] for x in rows(z)],[("finding","/dimensions/composition/findings/0"),("sections","/sections/0")])
    def test_authority_before_parent(self):
        with self.assertRaisesRegex(ValueError,"current import authority"):
            prepare(parent="/not-read",parent_seal="x",source="/not-read",native=None,legacy_files={},legacy_manifest=b"",legacy_raw=b"",candidate={},inventory={},new_raw=b"",permission_raw=b"{}",permission_sha256="0"*64,authorize=lambda *_:False,producer=b"{}")
