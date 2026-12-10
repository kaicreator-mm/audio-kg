import unittest
import numpy as np
from .vocal_phase_epoch_tracking import track_correlated_epochs
from .vocal_reference_envelope import compensate_envelope

class PhaseEnvelopeTests(unittest.TestCase):
    def test_phase_tracking(self):
        t=np.arange(96000)/48000
        f=220*2**(35*np.sin(2*np.pi*5*t)/1200)
        ph=np.cumsum(f)/48000
        x=(.2*np.cos(2*np.pi*ph)+.08*np.cos(4*np.pi*ph+.3)).astype("<f4")
        ticks=np.arange(0,len(x),480)
        m=track_correlated_epochs(x,np.c_[ticks,f[ticks]],24000,72000)
        self.assertIsNotNone(m)
        d=np.diff(ph[m]);self.assertLess(float(np.max(np.abs(d-1))),.15)
        self.assertIsNone(track_correlated_epochs(x,np.c_[ticks,np.zeros(len(ticks))],24000,72000))
    def test_reference_envelope(self):
        t=np.arange(96000)/48000
        low=.18*np.sin(2*np.pi*500*t); high=.18*np.sin(2*np.pi*3000*t)
        ref=(low+high).astype("<f4"); x=(low+.5*high).astype("<f4")
        a,b=24000,72000
        y,q=compensate_envelope(x,ref,a,b,explicit_dev=True)
        def ratio(v):
            z=v[a+4800:b-4800]; freqs=np.fft.rfftfreq(len(z),1/48000); spec=abs(np.fft.rfft(z*np.hanning(len(z))))**2
            return 10*np.log10(np.sum(spec[(freqs>2800)&(freqs<3200)])/np.sum(spec[(freqs>300)&(freqs<700)]))
        before=abs(ratio(x)-ratio(ref)); after=abs(ratio(y)-ratio(ref))
        print("CONTROL_ENVELOPE",before,after,flush=True)
        self.assertLessEqual(after,.8*before)
        self.assertEqual(len(x),len(y));np.testing.assert_array_equal(x[:a],y[:a]);np.testing.assert_array_equal(x[b:],y[b:])
        self.assertEqual(x[a],y[a]);self.assertEqual(x[b-1],y[b-1]);self.assertLessEqual(q["max_gain_db"],3.000001)
    def test_bypass_invalid(self):
        x=np.zeros(48000,dtype="<f4")
        y,q=compensate_envelope(x)
        np.testing.assert_array_equal(y,x);self.assertEqual(q["route"],"NO_CHANGE")
        with self.assertRaises(ValueError):compensate_envelope(x,np.ones(4800,dtype="<f4"),0,24000,explicit_dev=True)
        with self.assertRaises(ValueError):compensate_envelope(x,x,0,4800,explicit_dev=True)
