import unittest
import numpy as np
from .r46_pitch_adaptive import render_adaptive, _measure, _envelope_correct
from .test_r46_pitch_observe import fixture, measured_contour

class AdaptivePitchTest(unittest.TestCase):
    def call(self,x,**kw):
        args=dict(strength=1.,editable=(4800,43200),protected=((0,4800),(43200,48000)),generated_dev=True)
        args.update(kw)
        return render_adaptive(x,4800,43200,220,**args)
    def test_fractional_shift(self):
        for offset,strength in [(25,1.),(-25,1.),(40,.5),(-40,.5)]:
            with self.subTest(offset=offset,strength=strength):
                x=fixture(offset);before=measured_contour(x)
                y,r=self.call(x,strength=strength)
                self.assertEqual(r["state"],"RENDERED_GENERATED",r)
                after=measured_contour(y)
                print("fractional",offset,strength,"shift",r["shift_cents"],"center",after[0],"vibrato",before[1],after[1],"proxy",r["selected_max_shape_db"])
                self.assertLess(abs(after[0]-(before[0]+r["shift_cents"])),5)
                self.assertLess(abs(after[1]-before[1]),10)
                self.assertEqual(x[:4800].tobytes(),y[:4800].tobytes())
                self.assertEqual(x[43200:].tobytes(),y[43200:].tobytes())
                self.assertEqual(x.shape,y.shape)
    def test_envelope_equalization(self):
        # A known time-varying synthetic harmonic tilt; tests the proxy correction
        # independently of the pitch route, not real speech formants.
        t=np.arange(24000)/48000
        x=.3*np.cos(2*np.pi*220*t)+.10*np.cos(2*np.pi*660*t)+.08*np.cos(2*np.pi*1100*t)
        y=.3*np.cos(2*np.pi*220*t)+(.04+.02*np.sin(2*np.pi*2*t))*np.cos(2*np.pi*660*t)+.04*np.cos(2*np.pi*1100*t)
        z,g=_envelope_correct(x,y)
        before=np.mean([_measure(x[i:i+2048],y[i:i+2048]) for i in range(1024,20000,1024)])
        after=np.mean([_measure(x[i:i+2048],z[i:i+2048]) for i in range(1024,20000,1024)])
        print("envelope_proxy",before,after,"max_gain",g)
        self.assertLess(after,before)
        self.assertLessEqual(g,3.)
    def test_zero_strength(self):
        x=fixture(40);y,r=self.call(x,strength=0.)
        self.assertEqual(r["state"],"NO_CHANGE")
        self.assertEqual(x.tobytes(),y.tobytes())
    def test_out_of_bound(self):
        x=fixture(70);y,r=self.call(x)
        self.assertEqual(r["state"],"ABSTAIN",r)
        self.assertEqual(x.tobytes(),y.tobytes())
    def test_bad_strength(self):
        x=fixture(25);y,r=self.call(x,strength=1.5)
        self.assertEqual(r["reason"],"INVALID_STRENGTH")
    def test_guard_required(self):
        x=fixture(25);y,r=self.call(x,envelope_guard=False)
        self.assertEqual(r["reason"],"ENVELOPE_GUARD_REQUIRED")
    def test_protection(self):
        x=fixture(25);y,r=self.call(x,protected=((20000,21000),))
        self.assertEqual(r["reason"],"PROTECTION_OVERLAP")
        self.assertEqual(x.tobytes(),y.tobytes())
    def test_no_scope(self):
        x=fixture(25);y,r=self.call(x,generated_dev=False)
        self.assertEqual(r["reason"],"GENERATED_SCOPE_REQUIRED")

if __name__=="__main__":
    unittest.main()
