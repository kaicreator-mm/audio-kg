import unittest
import numpy as np
from music_algorithms import recurrence,recurrence_sequences
R=22050;H=512;B=round(4*R/H)
def chroma(notes):
    frames=len(notes)*B*H
    x=np.zeros((12,1+frames//H))
    for i,v in enumerate(notes):
        if v is not None:x[v,i*B:(i+1)*B]=1
    x[:,-1]=x[:,-2]
    return x,frames
class Tests(unittest.TestCase):
    def test_repeat(self):
        x,n=chroma([0,1,2,3,4,5,0,1,2,3,4,5])
        z=recurrence_sequences.observe(x,R,H,n)
        self.assertEqual(z["high_pairs"],6)
        self.assertEqual(z["max_sequence_blocks"],6)
        self.assertEqual(z["sequence_candidates"][0]["a"],[0,6*B*H])
        self.assertEqual(z["sequence_candidates"][0]["b"],[6*B*H,12*B*H])
    def test_constant(self):
        x,n=chroma([0]*20);z=recurrence_sequences.observe(x,R,H,n)
        self.assertEqual(z["high_pairs"],153)
        self.assertEqual(z["discriminative_state"],"ALL_ELIGIBLE_PAIRS_HIGH")
        self.assertTrue(z["legacy_cap_truncated"])
        self.assertEqual(z["max_sequence_blocks"],10)
    def test_silence(self):
        x,n=chroma([None]*8);z=recurrence_sequences.observe(x,R,H,n)
        self.assertEqual(z["eligible_pairs"],0)
        self.assertIsNone(z["high_pair_fraction"])
        self.assertEqual(z["sequence_candidates_total"],0)
    def test_gap(self):
        x,n=chroma([0,1,None,3,4,5,0,1,None,3,4,5])
        z=recurrence_sequences.observe(x,R,H,n)
        self.assertEqual(z["max_sequence_blocks"],3)
    def test_legacy_count(self):
        for notes in ([0]*20,[0,1,2,3,4,5]*2,[None]*8):
            x,n=chroma(notes);a=recurrence.observe(x,R,H,n);b=recurrence_sequences.observe(x,R,H,n)
            self.assertEqual(len(a["repetition_pairs"]),min(40,b["high_pairs"]))
            self.assertEqual(len(a["blocks"]),b["blocks"])
    def test_geometry(self):
        x,n=chroma([0]*8)
        with self.assertRaises(ValueError):recurrence_sequences.observe(x,44100,H,n)
        with self.assertRaises(ValueError):recurrence_sequences.observe(x[:,:-1],R,H,n)
if __name__=="__main__":unittest.main()
