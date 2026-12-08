import unittest
import numpy as np
from music_algorithms import recurrence,recurrence_sequences,recurrence_temporal
R=22050; H=512; B=round(4*R/H)
def make(parts):
    x=np.zeros((12,len(parts)*B+1))
    for i,notes in enumerate(parts):
        for ix,n in zip(np.array_split(np.arange(i*B,(i+1)*B),4),notes):
            if n is not None:x[n,ix]=1
    x[:,-1]=x[:,-2]
    return x,len(parts)*B*H
class Tests(unittest.TestCase):
    def test_order(self):
        x,n=make([[0,1,2,3],[4,4,4,4],[5,5,5,5],[3,2,1,0]])
        z=recurrence_temporal.observe(x,R,H,n)
        self.assertEqual(z["paired_counts"],dict(both_high=0,baseline_only=1,temporal_only=0,both_low=0))
    def test_identical(self):
        x,n=make([[0,1,2,3]]*8);z=recurrence_temporal.observe(x,R,H,n)
        self.assertEqual(z["matched_baseline"]["high_pairs"],z["temporal"]["high_pairs"])
        self.assertEqual(z["temporal"]["discriminative_state"],"ALL_ELIGIBLE_PAIRS_HIGH")
    def test_matched_invalid(self):
        x,n=make([[0,1,2,3]]*3+[[0,None,2,3]])
        z=recurrence_temporal.observe(x,R,H,n)
        self.assertEqual(z["legacy_usable_blocks"],4)
        self.assertEqual(z["matched_usable_blocks"],3)
        self.assertEqual(z["temporal"]["eligible_pairs"],0)
    def test_silence(self):
        x,n=make([[None]*4]*6);z=recurrence_temporal.observe(x,R,H,n)
        self.assertIsNone(z["temporal"]["high_pair_fraction"])
    def test_legacy_unchanged(self):
        x,n=make([[0,1,2,3]]*6)
        a=recurrence_sequences.observe(x,R,H,n);b=recurrence_temporal.observe(x,R,H,n)
        self.assertEqual(a,b["matched_baseline"])
        self.assertEqual(len(recurrence.observe(x,R,H,n)["repetition_pairs"]),min(40,a["high_pairs"]))
    def test_invalid(self):
        x,n=make([[0,1,2,3]]*6)
        with self.assertRaises(ValueError):recurrence_temporal.observe(x,44100,H,n)
if __name__=="__main__":unittest.main()
