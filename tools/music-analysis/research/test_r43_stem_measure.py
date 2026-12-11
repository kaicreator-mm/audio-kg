import unittest
import numpy as np
from r43_stem_measure import measure


class Stem(unittest.TestCase):
    def setUp(self):
        t=np.arange(8192)/48000
        self.d=(.2*np.sin(2*np.pi*375*t)).astype('<f4')
        self.o=(.1*np.sin(2*np.pi*375*t)+.15*np.cos(2*np.pi*750*t)).astype('<f4')
        self.s=(1024,7168)
        self.f=self.d+.5*self.o

    def arm(self,gain,bleed):
        y=self.f.copy();a,b=self.s
        y[a:b]=gain*self.d[a:b]+bleed*self.o[a:b]
        return y

    def test_identifiable_correlated(self):
        m=measure(self.d,self.o,self.f,self.arm(1,.1),self.s)
        self.assertEqual(m['reference_state'],'IDENTIFIABLE')
        self.assertAlmostEqual(m['baseline']['target_gain'],1,places=6)
        self.assertAlmostEqual(m['candidate']['target_gain'],1,places=6)
        self.assertAlmostEqual(m['leakage_attenuation']['db'],20*np.log10(5),places=5)
        self.assertGreater(m['si_sdr_gain_db'],1)
        self.assertTrue(m['outside_exact'])
        print('CORRELATED',m['leakage_attenuation'],m['si_sdr_gain_db'],m['singular_ratio'])

    def test_target_harm_not_hidden(self):
        m=measure(self.d,self.o,self.f,self.arm(-.5,.01),self.s)
        self.assertGreater(m['leakage_attenuation']['db'],30)
        self.assertAlmostEqual(m['candidate']['target_gain'],-.5,places=6)
        self.assertAlmostEqual(m['candidate']['target_gain_error'],1.5,places=6)
        self.assertGreater(m['candidate']['direct_error_energy'],m['baseline']['direct_error_energy'])
        print('HARM',m['leakage_attenuation'],m['candidate']['target_gain'],m['si_sdr_gain_db'])

    def test_nonidentifiable_and_silence(self):
        for o,state in ((self.d,'NONIDENTIFIABLE'),(np.zeros_like(self.d),'SILENT_OTHER')):
            m=measure(self.d,o,self.f,self.arm(1,.1),self.s)
            self.assertEqual(m['reference_state'],state)
            self.assertIsNone(m['candidate']['target_gain'])
            self.assertIsNone(m['leakage_attenuation']['db'])
            self.assertIsNotNone(m['candidate']['direct_error_energy'])
        m=measure(np.zeros_like(self.d),self.o,self.f,self.arm(1,.1),self.s)
        self.assertEqual(m['reference_state'],'SILENT_TARGET')
        self.assertIsNone(m['candidate']['relative_direct_error'])

    def test_support_and_geometry(self):
        y=self.arm(1,.1);y[0]=.7
        m=measure(self.d,self.o,self.f,y,self.s)
        self.assertFalse(m['outside_exact'])
        self.assertEqual(m['outside_frames'],2048)
        self.assertNotEqual(m['pcm_sha256']['frozen'],m['pcm_sha256']['candidate'])
        with self.assertRaises(ValueError):measure(self.d,self.o,self.f,y[:-1],self.s)
        with self.assertRaises(ValueError):measure(self.d,self.o,self.f,y,(0,10))


if __name__=='__main__':unittest.main()
