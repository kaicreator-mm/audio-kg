import unittest
import numpy as np
from .vocal_pitch_modulation import describe,windows,WINDOW,HOP,RATE
class ModulationTests(unittest.TestCase):
    def contour(self,c):
        return 220*2**(np.asarray(c)/1200)
    def test_steady(self):
        q=describe(np.ones(WINDOW)*220);self.assertTrue(q["steady_candidate"]);self.assertFalse(q["modulation_candidate"])
    def test_glide(self):
        q=describe(self.contour(np.arange(WINDOW)*HOP/RATE*200))
        self.assertTrue(q["glide_candidate"]);self.assertAlmostEqual(q["slope_cents_per_second"],200)
    def test_vibrato(self):
        t=np.arange(WINDOW)*HOP/RATE
        q=describe(self.contour(40*np.sin(2*np.pi*5*t)))
        self.assertTrue(q["modulation_candidate"]);self.assertAlmostEqual(q["modulation_hz"],5,places=5);self.assertAlmostEqual(q["modulation_amplitude_cents"],40,places=5)
    def test_combined(self):
        t=np.arange(WINDOW)*HOP/RATE
        q=describe(self.contour(200*t+40*np.sin(2*np.pi*6*t)))
        self.assertTrue(q["modulation_candidate"])
    def test_octave_jump(self):
        q=describe([220]*30+[440]*30)
        self.assertFalse(q["modulation_candidate"]);self.assertFalse(q["glide_candidate"])
    def test_gap(self):
        r=[(i*HOP,220.) for i in range(120)];r[59]=(59*HOP,0.)
        self.assertEqual(len(windows(r)),1);self.assertEqual(windows(r)[0]["start_sample"],60*HOP)
        self.assertEqual(windows(r[:40]+r[80:]),[])
    def test_invalid(self):
        with self.assertRaises(ValueError):describe([0]*60)
        with self.assertRaises(ValueError):windows([(0,220),(0,220)])
