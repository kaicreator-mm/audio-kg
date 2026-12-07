"""P04 exact baseline compatibility with independently versioned R3 profiles."""
import unittest,pathlib,hashlib
import numpy as np
from music_algorithms import recurrence, recurrence_profiles, recurrence_sequences, recurrence_temporal
class Tests(unittest.TestCase):
    def test_frozen_blob(self):
        b=pathlib.Path(recurrence.__file__).read_bytes()
        self.assertEqual(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest(),"ecdbb723cf6f7ba94cea34b37233a922c483f1f7")
    def test_profiles(self):
        rng=np.random.default_rng(42)
        for duration in (1,3,12,20,61,360):
            for mode in ("random","constant","zero"):
                N=duration*22050
                x=rng.random((12,1+N//512),dtype=np.float32)
                if mode=="constant":x[:]=1
                elif mode=="zero":x[:]=0
                old=recurrence.observe(x,22050,512,N)
                A,spans,valid,block=recurrence_profiles.block_profiles(x,22050,512,N)
                self.assertEqual(old["blocks"],[dict(interval=s,usable=v) for s,v in zip(spans,valid)])
                self.assertEqual(old["block_frames"],block)
                z=recurrence_sequences.observe(x,22050,512,N)
                self.assertEqual(len(old["repetition_pairs"]),min(40,z["high_pairs"]))
                t=recurrence_temporal.observe(x,22050,512,N)
                self.assertEqual(sum(t["paired_counts"].values()),t["temporal"]["eligible_pairs"])
if __name__=="__main__":unittest.main()
