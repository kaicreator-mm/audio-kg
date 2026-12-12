import unittest
import numpy as np
from breath_target import Event,render,FADE

class TestBreath(unittest.TestCase):
    def setUp(self):
        self.x=(.2*np.sin(2*np.pi*500*np.arange(48000)/48000)).astype(np.float32)
        self.e=Event(12000,24000,-30)
    def test_target(self):
        y,r=render(self.x,[self.e]); c=y[12000+FADE:24000-FADE].astype(float)
        self.assertAlmostEqual(20*np.log10(np.sqrt(np.mean(c*c))),-30,places=5)
    def test_outside(self):
        y,_=render(self.x,[self.e]); np.testing.assert_array_equal(y[:12000],self.x[:12000]); np.testing.assert_array_equal(y[24000:],self.x[24000:])
    def test_endpoints(self):
        y,_=render(self.x,[self.e]); self.assertEqual(y[12000],self.x[12000]); self.assertEqual(y[23999],self.x[23999])
    def test_neutral(self):
        for es,cap in [([],18),([Event(12000,24000,-6)],18),([self.e],0)]:
            y,r=render(self.x,es,cap); self.assertEqual(r['state'],'IDENTITY'); self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_cap(self):
        y,r=render(self.x,[Event(12000,24000,-80)],6); self.assertEqual(r['events'][0]['cut_db'],6); self.assertTrue(r['events'][0]['capped'])
    def test_stereo_link(self):
        x=np.column_stack((self.x,self.x*.5)); y,_=render(x,[self.e]); np.testing.assert_array_equal(y[:,0]*.5,y[:,1])
    def test_silence(self):
        x=np.zeros_like(self.x); y,r=render(x,[self.e]); self.assertIsNone(r['events'][0]['input_core_dbfs']); self.assertEqual(y.tobytes(),x.tobytes())
    def test_invalid(self):
        for es in [[Event(0,100,-30)],[Event(0,12000,-30),Event(10000,24000,-30)],[Event(True,12000,-30)],[Event(0,12000,float('nan'))],[Event(0,49000,-30)]]:
            with self.assertRaises(ValueError): render(self.x,es)
    def test_bad_pcm(self):
        for x in [self.x.astype(float),self.x*10,np.full_like(self.x,np.nan),self.x[:100]]:
            with self.assertRaises(ValueError): render(x,[self.e])
    def test_multi_immutable(self):
        old=self.x.tobytes(); y,r=render(self.x,[self.e,Event(24000,36000,-35)]); self.assertEqual(len(r['events']),2); self.assertEqual(self.x.tobytes(),old); self.assertTrue(np.all(np.abs(y)<=np.abs(self.x)))
    def test_wrong_event_harms_tone(self):
        y,r=render(self.x,[self.e]); self.assertGreater(r['events'][0]['cut_db'],10); self.assertLess(np.linalg.norm(y[13000:23000]),np.linalg.norm(self.x[13000:23000])*.3)
if __name__=='__main__':unittest.main()
