import unittest
from .vocal_boundary_reference import parse_htk,boundary_score
class BoundaryTests(unittest.TestCase):
    def test_exact_htk(self):
        q=parse_htk(b"0 125000 SP\n125000 250000 k\n250000 1000000 a\n",sample_rate=48000,frames=4800)
        self.assertEqual(q["internal_boundaries"],[125000,250000]);self.assertEqual(q["coverage"],"FULL")
    def test_partial(self):
        q=parse_htk(b"1 12345 AP\n12345 20000 a",sample_rate=16000,frames=64)
        self.assertEqual(q["coverage"],"PARTIAL");self.assertEqual(q["covered_ticks"],[1,20000])
    def test_invalid(self):
        for r in (b"0 2 a\n3 4 i",b"0 3 a\n2 4 i",b"0 0 a",b"0 40001 a",b"0 2 a extra",b"0.0 2 a"):
            with self.assertRaises(ValueError):parse_htk(r,sample_rate=16000,frames=64)
    def test_one_to_one(self):
        q=boundary_score([10,12],[11],1);self.assertEqual((q["tp"],q["fp"],q["fn"]),(1,0,1))
    def test_max_cardinality(self):
        q=boundary_score([10,13],[8,11],2);self.assertEqual(q["pairs"],[[10,8],[13,11]])
    def test_min_error(self):
        q=boundary_score([10,20],[8,11,19],2);self.assertEqual(q["pairs"],[[10,11],[20,19]])
    def test_empty(self):
        q=boundary_score([10],[],1);self.assertEqual(q["fn"],1);self.assertIsNone(q["matched_mae_ticks"]);self.assertEqual(q["f1"],0)
    def test_bad_clock(self):
        for r in ([10,10],[10,9],[True],[1.2],[-1]):
            with self.assertRaises(ValueError):boundary_score(r,[],1)
    def test_same_label(self):
        q=parse_htk(b"0 100 a\n100 200 a",sample_rate=16000,frames=1);self.assertEqual(q["internal_boundaries"],[100])
