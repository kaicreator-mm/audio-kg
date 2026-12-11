import unittest
import numpy as np
from r43_pitch_degradation import degrade, STRATA


def tone(n, amp=.2):
    t=np.arange(n)/48000
    return (amp*np.sin(2*np.pi*440*t)).astype('<f4')


def peak(x):
    # Independent FFT peak in the interior; zero padding only for frequency readout.
    z=x[len(x)//4:3*len(x)//4].astype(float)
    p=abs(np.fft.rfft(z*np.hanning(len(z)), n=262144))
    return np.argmax(p)*48000/262144


class Degrade(unittest.TestCase):
    def test_six_short_strata(self):
        x=tone(18001); original=x.copy()
        rows=[]
        for cents in STRATA:
            if cents==0:continue
            y,q=degrade(x,cents)
            self.assertEqual(q['state'],'RENDERED')
            self.assertEqual(len(y),len(x))
            self.assertGreaterEqual(q['stretch_coverage_frames'],q['stretch_frames'])
            e=abs(1200*np.log2(peak(y)/(440*2**(cents/1200))))
            tail=float(np.sqrt(np.mean(y[-960:].astype(float)**2)))
            rows.append((cents,len(y),float(e),tail,q['attempted_peak']))
            self.assertLess(e,12)
            self.assertGreater(tail,.02)
        np.testing.assert_array_equal(x,original)
        print('SIX_STRATA',rows,flush=True)
    def test_identity_and_clock(self):
        x=tone(48000);y,q=degrade(x,0)
        np.testing.assert_array_equal(x,y);self.assertIsNot(x,y)
        self.assertEqual(q['input_sha256'],q['output_sha256'])
        for c in (-200,200):
            y,q=degrade(x,c)
            self.assertEqual(len(y),48000);self.assertEqual(q['state'],'RENDERED')
            self.assertLess(abs(1200*np.log2(peak(y)/(440*2**(c/1200)))),12)
    def test_invalid_and_peak(self):
        x=tone(18000)
        for v in (x[:17999],x.astype(float),x*10):
            with self.assertRaises(ValueError):degrade(v,50)
        for c in (True,50.,201):
            with self.assertRaises(ValueError):degrade(x,c)
        # Actual peak guard witness (a square-like signal whose resampling rings).
        t=np.arange(18000)/48000
        v=np.sign(np.sin(2*np.pi*440*t)).astype('<f4')
        y,q=degrade(v,200)
        print('PEAK_CONTROL',q['state'],q['attempted_peak'],flush=True)
        self.assertEqual(q['state'],'ABSTAIN_PEAK')
        np.testing.assert_array_equal(y,v)

if __name__=='__main__':unittest.main(verbosity=2)
