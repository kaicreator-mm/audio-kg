import unittest
import numpy as np
from .vocal_note_segments import segment
def rows(c):
    return [(i*256,float(440*2**(x/1200))) for i,x in enumerate(c)]
class SegmentTests(unittest.TestCase):
    def test_step(self):
        r=segment(rows([0]*20+[200]*20));self.assertEqual([x["frames"] for x in r],[20,20])
    def test_vibrato(self):
        r=rows(90*np.sin(2*np.pi*5.5*np.arange(100)*.016))
        self.assertEqual(len(segment(r)),1);self.assertGreater(len(segment(r,"rounded")),1)
    def test_glide(self):
        self.assertEqual(len(segment(rows(np.linspace(0,600,100)))),1)
    def test_gap(self):
        r=rows([0]*12);r[5]=(5*256,None);r[6]=(6*256,0)
        self.assertEqual([s["frames"] for s in segment(r)],[5,5])
        self.assertEqual([s["frames"] for s in segment(r[:3]+r[7:])],[3,5])
    def test_short(self):
        self.assertTrue(segment(rows([0]*3))[0]["short_run"])
    def test_support(self):
        r=segment(rows([0]*70+[200]*70))
        for s in r:
            for w in s["modulation_windows"]:
                self.assertGreaterEqual(w["start_sample"],s["start_sample"])
                self.assertLessEqual(w["last_sample"],s["last_sample"])
    def test_invalid(self):
        with self.assertRaises(ValueError):segment([(0,220),(0,220)])
