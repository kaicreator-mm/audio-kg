import unittest
import numpy as np
from anchored_pv import render, _pv

class Tests(unittest.TestCase):
    def fixture(self):
        n=144000; t=np.arange(n)/48000
        x=(.15*np.sin(2*np.pi*220*t)).astype(np.float32)
        for a in (36000,96000): x[a]+=.6
        return x
    def test_exact_cores(self):
        x=self.fixture(); old=x.copy()
        for stretch in (.85,1.1,1.2):
            r=render(x,stretch,[36000,96000]); self.assertEqual(r.status,'RENDERED'); self.assertEqual(len(r.audio),round(len(x)*stretch))
            for a,b in zip((36000,96000),r.anchors): np.testing.assert_array_equal(r.audio[b-480:b+481],x[a-480:a+481])
        np.testing.assert_array_equal(x,old)
    def test_seams(self):
        x=self.fixture(); r=render(x,1.1,[36000,96000]); self.assertEqual(r.status,'RENDERED')
        for a,b in zip((36000,96000),r.anchors):
            for offset in (-481,-480,480,481): self.assertEqual(r.audio[b+offset],x[a+offset])
    def test_neutral(self):
        x=self.fixture(); r=render(x,1,[36000]); self.assertEqual(r.status,'IDENTITY'); np.testing.assert_array_equal(r.audio,x); self.assertFalse(np.shares_memory(r.audio,x))
    def test_short_gap_abstain(self):
        x=self.fixture(); r=render(x,1.1,[3000]); self.assertEqual(r.reason,'GAP_SUPPORT'); np.testing.assert_array_equal(r.audio,x)
    def test_extreme_ratio_abstain(self):
        x=self.fixture(); r=render(x,1.25,[36000]); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_invalid_anchors(self):
        x=self.fixture()
        for a in ([],[True],[96000,36000],[36000,36000],[36000,36200],[0],[144000],[1.5]):
            with self.subTest(a=a), self.assertRaises(ValueError): render(x,1.1,a)
    def test_invalid_input(self):
        x=self.fixture()
        for y in (x.astype(float),x.reshape(2,-1),x*10,np.full_like(x,np.nan)):
            with self.assertRaises(ValueError): render(y,1.1,[36000])
        for s in (True,np.nan,1.3):
            with self.assertRaises(ValueError): render(x,s,[36000])
    def test_silence(self):
        r=render(np.zeros(144000,np.float32),1.1,[36000]); self.assertEqual(r.status,'RENDERED'); self.assertFalse(np.any(r.audio))
    def test_repeat(self):
        x=self.fixture(); a=render(x,1.1,[36000]); b=render(x,1.1,[36000]); np.testing.assert_array_equal(a.audio,b.audio)
    def test_three_four_anchors(self):
        x=self.fixture()
        for centers in ([24000,60000,100000],[24000,56000,88000,120000]):
            r=render(x,1.1,centers); self.assertEqual(r.status,"RENDERED")
            for a,b in zip(centers,r.anchors): np.testing.assert_array_equal(r.audio[b-480:b+481],x[a-480:a+481])
    def test_baseline(self):
        x=self.fixture(); r=_pv.phase_vocoder(x,1.1); self.assertEqual(r.status,'RENDERED'); self.assertEqual(len(r.audio),158400)
if __name__=='__main__': unittest.main()
