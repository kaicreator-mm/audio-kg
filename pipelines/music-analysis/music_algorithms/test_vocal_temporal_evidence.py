import unittest
import numpy as np
from .vocal_temporal_evidence import describe


class TemporalEvidence(unittest.TestCase):
    def setUp(self):
        t = np.arange(16000)/16000
        self.x = np.sin(2*np.pi*220*t)
        self.y = np.sin(2*np.pi*220*t) + (t > .5)*np.sin(2*np.pi*2200*t)

    def test_gain(self):
        a, b = (describe(x, [220]*28) for x in (self.y, self.y*1e-8))
        self.assertAlmostEqual(a['shape_flux_max'], b['shape_flux_max'], places=12)

    def test_shape_change(self):
        a, b = (describe(x, [220]*28) for x in (self.x, self.y))
        self.assertGreater(b['shape_flux_max'], a['shape_flux_max']+.1)

    def test_gap(self):
        r = describe(self.x, [220]*13+[None]*2+[440]*13)
        self.assertEqual((r['pitch_pairs'], r['octave_like_steps'], r['voiced_runs']), (24, 0, 2))

    def test_octave(self):
        r = describe(self.x, [220]*14+[440]*14)
        self.assertEqual((r['pitch_pairs'], r['octave_like_steps'], r['voiced_runs']), (27, 1, 1))

    def test_silence(self):
        r = describe(np.zeros(16000), [None]*28)
        self.assertEqual(r['spectral_pairs'], 0)
        self.assertIsNone(r['shape_flux_max'])
        self.assertIsNone(r['pitch_step_abs_median_cents'])

    def test_invalid(self):
        for x, p in ((self.x[:100], [220]*28), (self.x, [220]*27), (self.x, [0]*28), (self.x, [np.nan]*28)):
            with self.assertRaises(ValueError):
                describe(x, p)
