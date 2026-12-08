import unittest
from v02_d03_matched_aggregate import counts
class Tests(unittest.TestCase):
    def fixture(self):
        return dict(frames=858,pyin_candidates=18,spectral_candidates=717,both_candidate=18,pyin_only=0,spectral_only=699,both_abstain=141,within_50_cents=18,octave_difference=0,other_difference=0,truth="NOT_ASSESSED")
    def test_partition(self):
        self.assertEqual(counts(self.fixture())["both_candidate"],18)
    def test_bad_partition(self):
        for delta in (dict(frames=857),dict(both_abstain=140),dict(octave_difference=1),dict(pyin_only=-1),dict(truth="ASSESSED")):
            with self.assertRaises(ValueError):counts(dict(self.fixture(),**delta))
