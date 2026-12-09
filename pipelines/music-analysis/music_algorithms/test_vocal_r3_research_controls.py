import unittest
import numpy as np
from .vocal_source_filter import describe
from .vocal_phase_advance import refine

class ResearchControls(unittest.TestCase):
    def test_envelope_scale(self):
        t=np.arange(2048)/16000
        x=np.sin(2*np.pi*220*t)+.3*np.sin(2*np.pi*660*t)
        np.testing.assert_allclose(describe(x)["log_envelope"],describe(x*1e-9)["log_envelope"],atol=1e-8)
    def test_envelope_difference(self):
        rng=np.random.default_rng(45)
        x=rng.normal(size=2048)
        y=np.convolve(x,[1,-.9],mode="same")
        self.assertGreater(np.linalg.norm(np.array(describe(x)["log_envelope"])-describe(y)["log_envelope"]),.1)
    def test_envelope_silence(self):
        self.assertIsNone(describe(np.zeros(2048)))
        self.assertIsNone(describe(np.ones(2048)))
    def test_phase_tones(self):
        t=np.arange(2304)/16000
        for hz in (110.3,220.7,442.1,875.5):
            r=refine(np.sin(2*np.pi*hz*t),hz)
            self.assertLess(abs(r["local_frequency_hz"]-hz),.1)
            self.assertIsNone(r["selected_f0"])
    def test_phase_gain(self):
        x=np.sin(2*np.pi*220.7*np.arange(2304)/16000)
        self.assertAlmostEqual(refine(x,220)["local_frequency_hz"],refine(x*1e-10,220)["local_frequency_hz"],places=9)
    def test_phase_no_signal(self):
        self.assertIsNone(refine(np.zeros(2304),220))
        self.assertIsNone(refine(np.ones(2304),220))
    def test_invalid(self):
        for fn,args in ((describe,(np.ones(10),)),(describe,(np.ones(2048),10)),(refine,(np.ones(2304),0)),(refine,(np.ones(10),220)),(refine,(np.full(2304,np.nan),220))):
            with self.assertRaises(ValueError):fn(*args)
