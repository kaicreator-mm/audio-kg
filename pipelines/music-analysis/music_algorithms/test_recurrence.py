import unittest
import numpy as np
from music_algorithms.recurrence import observe

class Recurrence(unittest.TestCase):
    def test_repeat_and_boundary(self):
        r=22050;h=512;b=round(4*r/h);n=5*b*h
        x=np.zeros((12,1+n//h))
        for i,pc in enumerate((0,4,7,0,4)):x[pc,i*b:(i+1)*b]=1
        z=observe(x,r,h,n)
        self.assertEqual([q["frame"] for q in z["boundaries"]],[i*b*h for i in range(1,5)])
        self.assertEqual([(q["a"][0],q["b"][0]) for q in z["repetition_pairs"]],[(0,3*b*h),(b*h,4*b*h)])
        self.assertEqual(z["section_truth"],"NOT_ASSESSED")
        z=observe(np.zeros_like(x),r,h,n)
        self.assertEqual(z["state"],"INSUFFICIENT_FEATURES")
        self.assertEqual((z["boundaries"],z["repetition_pairs"]),([],[]))
        x[:,3*b:4*b]=0
        z=observe(x,r,h,n)
        self.assertFalse(z["blocks"][3]["usable"])
        self.assertEqual(len(z["repetition_pairs"]),1)
        with self.assertRaises(ValueError):observe(x[:11],r,h,n)
if __name__=="__main__":unittest.main()
