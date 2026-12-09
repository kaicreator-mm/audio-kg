import unittest
from v02_r31_structure_selection import select
class StructureSelectionTests(unittest.TestCase):
    def test_distant(self):
        c={"sample_rate_hz":1,"frame_count":100,"source_channels":2}
        s={"clock":c,"acceptedClaims":0,"canonical_sections":"NOT_RUN","boundary_groups":[{"state":"TWO_ROUTE_AGREEMENT_NOT_TRUTH","novelty":{"frame":50}}]}
        x=select([(0.1,32,40),(2.,40,48),(.2,72,80)],c,s)
        self.assertEqual(x["selected"][0]["native_frames"],[72,80]);self.assertEqual(x["reason"],"STRUCTURAL_CANDIDATE_AND_TEMPORAL")
    def test_temporal(self):
        c={"sample_rate_hz":1,"frame_count":100,"source_channels":2}
        s={"clock":c,"acceptedClaims":0,"canonical_sections":"NOT_RUN","boundary_groups":[]}
        self.assertEqual(select([(.1,32,40),(2.,40,48),(.2,72,80)],c,s)["reason"],"TEMPORAL_ONLY")
    def test_clock(self):
        c={"sample_rate_hz":1,"frame_count":100,"source_channels":2}
        with self.assertRaises(ValueError):select([(1,0,8),(2,8,16)],c,{"clock":{},"acceptedClaims":0})
