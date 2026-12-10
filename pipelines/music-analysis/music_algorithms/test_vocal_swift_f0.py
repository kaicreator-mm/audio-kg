import unittest
import numpy as np
from .vocal_swift_f0 import SwiftPitch

class SwiftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.model=SwiftPitch()
    def test_tone(self):
        x=.5*np.sin(2*np.pi*220*np.arange(16000)/16000)
        q=self.model.infer(x)["rows"];v=[h for t,h in q if h>0]
        self.assertGreater(len(v),40)
        self.assertLess(abs(np.median(v)-220),5)
    def test_clock(self):
        q=self.model.infer(np.zeros(16000))["rows"]
        self.assertTrue(all(b[0]-a[0]==256 for a,b in zip(q,q[1:])))
    def test_invalid(self):
        for x in (np.zeros(100),np.full(16000,np.nan),np.full(16000,2),np.zeros((16000,2))):
            with self.assertRaises(ValueError):self.model.infer(x)
