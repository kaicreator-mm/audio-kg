import unittest
import numpy as np
from .r46_timbre_transition import smooth_generated,_hash

def fixture():
    t=np.arange(48000)/48000
    # The reference has a legitimate smooth harmonic-balance transition.
    q=.5+.5*np.tanh((t-.5)/.045)
    ref=.34*np.cos(2*np.pi*220*t)+(.07+.025*q)*np.cos(2*np.pi*660*t)+.055*np.cos(2*np.pi*1100*t)
    # Extra abrupt spectral tilt, no pitch change. Preserve the legitimate
    # reference contrast rather than flattening the entire transition.
    g=np.where(t<.5,.55,1.15)
    x=.34*np.cos(2*np.pi*220*t)+g*(.07+.025*q)*np.cos(2*np.pi*660*t)+g*.055*np.cos(2*np.pi*1100*t)
    return x.astype("<f4"),ref.astype("<f4")

class TransitionTests(unittest.TestCase):
    def call(self,x,r,**kw):
        args=dict(regions=((4800,24000),(24000,43200)),protected=((0,4800),(43200,48000)),
            clock_id="native",expected_hashes=(_hash(x),_hash(r)),authorize_transition=lambda q:True,generated_dev=True)
        args.update(kw);return smooth_generated(x,r,**args)
    def test_actual_transition(self):
        x,r=fixture();y,q=self.call(x,r)
        self.assertEqual(q["state"],"RENDERED_GENERATED",q)
        self.assertGreater(abs(q["reference_contrast_db"]),.5)
        self.assertLess(q["contrast_error_after_db"],q["contrast_error_before_db"])
        self.assertLess(q["local_band_error_after_db"],q["local_band_error_before_db"])
        self.assertEqual(x[:4800].tobytes(),y[:4800].tobytes())
        self.assertEqual(x[43200:].tobytes(),y[43200:].tobytes())
        self.assertEqual(x.shape,y.shape)
        # Independent dominant spectral peak on both interior regions.
        for a,b in [(9600,19200),(28800,38400)]:
            f=np.fft.rfftfreq(b-a,1/48000)
            self.assertEqual(f[np.argmax(np.abs(np.fft.rfft(y[a:b]*np.hanning(b-a))))],220)
        print("contrast",q["reference_contrast_db"],q["source_contrast_db"],q["output_contrast_db"],
              "error",q["contrast_error_before_db"],q["contrast_error_after_db"],"local",q["local_band_error_before_db"],q["local_band_error_after_db"])
    def test_identity(self):
        x,r=fixture();y,q=self.call(r,r)
        self.assertEqual(q["state"],"NO_CHANGE");self.assertEqual(y.tobytes(),r.tobytes())
    def test_gap(self):
        x,r=fixture();self.assertEqual(self.call(x,r,regions=((4800,23000),(24000,43200)))[1]["reason"],"ADJACENT_SUPPORT_REQUIRED")
    def test_protected(self):
        x,r=fixture();y,q=self.call(x,r,protected=((23900,24100),))
        self.assertEqual(q["reason"],"PROTECTED");self.assertEqual(x.tobytes(),y.tobytes())
    def test_denied(self):
        x,r=fixture();self.assertEqual(self.call(x,r,authorize_transition=lambda q:False)[1]["reason"],"AUTHORITY")
    def test_binding(self):
        x,r=fixture();self.assertEqual(self.call(x,r,expected_hashes=("a","b"))[1]["reason"],"SOURCE_BINDING")
    def test_scope(self):
        x,r=fixture();self.assertEqual(self.call(x,r,generated_dev=False)[1]["reason"],"GENERATED_SCOPE_REQUIRED")
    def test_zero_strength(self):
        x,r=fixture();y,q=self.call(x,r,strength=0)
        self.assertEqual(q["state"],"NO_CHANGE");self.assertEqual(x.tobytes(),y.tobytes())
if __name__=="__main__":unittest.main()
