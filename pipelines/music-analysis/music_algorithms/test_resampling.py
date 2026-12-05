import unittest
from fractions import Fraction
import numpy as np
from scipy.signal import resample_poly
from music_algorithms.resampling import resample_pcm

class Resampling(unittest.TestCase):
    def test_actual_legacy_parity(self):
        n=33077;r=22050;s=16000;t=np.arange(n)/r
        x=np.stack((.15*np.sin(2*np.pi*330*t),.1*np.sin(2*np.pi*440*t)),axis=1).astype("<f4")
        y,method=resample_pcm(x,r,s)
        old=resample_poly(x,320,441,axis=0,window=("kaiser",5.),padtype="constant")[:round(Fraction(n*s,r))]
        np.testing.assert_array_equal(y,old)
        self.assertEqual(method["up"],320);self.assertEqual(method["down"],441)
        y,_=resample_pcm(x,r,r)
        np.testing.assert_array_equal(x,y)
        with self.assertRaisesRegex(ValueError,"byte bound"):resample_pcm(x,r,s,max_bytes=8)
    def test_ties_even_and_geometry(self):
        for n in (3,5,7):
            x=np.arange(n,dtype="<f4")[:,None]
            y,_=resample_pcm(x,16000,8000)
            self.assertEqual(len(y),round(Fraction(n,2)))
        with self.assertRaisesRegex(ValueError,"input geometry"):resample_pcm(np.ones(10),16000,8000)
        with self.assertRaisesRegex(ValueError,"resampling rate"):resample_pcm(np.zeros((10,1),dtype="<f4"),16000,100)
if __name__=="__main__":unittest.main()
