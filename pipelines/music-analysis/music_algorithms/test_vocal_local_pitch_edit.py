import unittest
import numpy as np
from .vocal_local_pitch_edit import edit_local_pitch

class LocalPitchTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(96000)/48000
        self.x=(.27*np.cos(2*np.pi*200*t)+.1*np.cos(2*np.pi*400*t)+.05*np.cos(2*np.pi*600*t)).astype("<f4")
        self.m=np.arange(24000,72001,240,dtype=np.int64)
    def test_no_change(self):
        y,q=edit_local_pitch(self.x)
        np.testing.assert_array_equal(y,self.x)
        self.assertIsNot(y,self.x)
        self.assertEqual(q["route"],"NO_CHANGE")
    def test_both_directions(self):
        for c in (-50,50):
            y,q=edit_local_pitch(self.x,self.m,c,explicit_dev=True)
            self.assertEqual(len(y),len(self.x))
            a,b=q["start"],q["stop"]
            np.testing.assert_array_equal(y[:a],self.x[:a])
            np.testing.assert_array_equal(y[b:],self.x[b:])
            self.assertEqual(y[a],self.x[a]); self.assertEqual(y[b-1],self.x[b-1])
            z=y[a+4800:b-4800]
            f=np.fft.rfftfreq(len(z),1/48000)
            hz=f[np.argmax(np.abs(np.fft.rfft(z*np.hanning(len(z)))))]
            self.assertLessEqual(abs(1200*np.log2(hz/(200*2**(c/1200)))),10)
            self.assertLessEqual(np.max(np.abs(y)),1)
    def test_invalid(self):
        for marks in (self.m[::-1],self.m.astype(float),self.m[:3],self.m+len(self.x),np.r_[self.m[:20],self.m[21:]]):
            with self.assertRaises(ValueError):
                edit_local_pitch(self.x,marks,50,explicit_dev=True)
        for c in (True,np.bool_(True),25,float("nan"),"50"):
            with self.assertRaises(ValueError):
                edit_local_pitch(self.x,self.m,c,explicit_dev=True)
        with self.assertRaises(ValueError):
            edit_local_pitch(self.x,self.m,50)
