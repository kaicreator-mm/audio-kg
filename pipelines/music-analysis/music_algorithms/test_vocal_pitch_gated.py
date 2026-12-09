import unittest
import numpy as np
from .vocal_pitch_gated import gated
class GateTests(unittest.TestCase):
    def test_preserve(self):
        self.assertEqual(gated(220,220,.9,440,.99),220)
        self.assertIsNone(gated(None,220,.3,220,.9))
    def test_gate(self):
        self.assertEqual(gated(0,220,.35,220,.9),220)
        for r,c,h,p in ((440,.35,220,.9),(220,.2,220,.9),(220,.35,220,.7),(220,.35,0,.9)):
            self.assertEqual(gated(0,r,c,h,p),0)
    def test_phase(self):
        t=np.arange(2304)/16000
        self.assertEqual(gated(0,220,.35,220,.9,np.sin(2*np.pi*220*t),True),220)
        self.assertEqual(gated(0,220,.35,220,.9,np.zeros(2304),True),0)
        self.assertEqual(gated(0,220,.35,220,.9,None,True),0)
    def test_invalid(self):
        with self.assertRaises(ValueError):gated(0,220,float("nan"),220,.9)
