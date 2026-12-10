import unittest,copy
from v02_r31_compact_vocal import pack_clip,unpack_clip,sha,canonical
class CompactTests(unittest.TestCase):
    def setup_clip(self):
        cards={"abc:foo":{"role":"estimated_vocals","metric":"x","unit":"Hz","kind":"CANDIDATE","support_centers":[1,2],"value":3.25},"abc:bar":{"role":"estimated_vocals","metric":"x","unit":"Hz","kind":"CANDIDATE","support_centers":[3,4],"value":1.0}}
        a={"inventory_sha256":sha(canonical(cards))};s={"anchor":a,"request_sha256":sha(canonical(a)),"prompt":"test","cards":cards}
        c={"kind":"candidate","rows":{k:{"state":"UNKNOWN"} for k in cards}}
        return s,c
    def test_lossless(self):
        s,c=self.setup_clip();self.assertEqual(unpack_clip(pack_clip(s,c)),(s,c))
    def test_unknown(self):
        s,c=self.setup_clip();self.assertEqual(unpack_clip(pack_clip(s)),(s,None))
    def test_stat_drift(self):
        s,c=self.setup_clip();q=pack_clip(s,c);q["groups"][0]["navigation"]["median"]=99
        with self.assertRaises(ValueError):unpack_clip(q)
    def test_duplicate(self):
        s,c=self.setup_clip();q=pack_clip(s,c);q["groups"][0]["rows"].append(q["groups"][0]["rows"][0])
        with self.assertRaises(ValueError):unpack_clip(q)
    def test_value_drift(self):
        s,c=self.setup_clip();q=pack_clip(s,c);q["groups"][0]["rows"][0][4]=99
        with self.assertRaises(ValueError):unpack_clip(q)
