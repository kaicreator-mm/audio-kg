import unittest
import numpy as np
from .vocal_octave_subspace import compare_octave


class OctaveSubspace(unittest.TestCase):
    def setUp(self):
        t = np.arange(2048)/16000
        self.lo = np.sin(2*np.pi*220*t)
        self.hi = np.sin(2*np.pi*440*t)

    def test_exclusive_shared(self):
        r = compare_octave(self.lo, self.hi, 220, 440)
        self.assertGreater(r["vocal"]["incremental_odd_fraction"], .99)
        self.assertGreater(r["residual"]["shared_even_fraction"], .99)
        self.assertLess(r["residual"]["incremental_odd_fraction"], 1e-10)
        self.assertIsNone(r["selected_f0"])

    def test_scale(self):
        a = compare_octave(self.lo+self.hi, self.hi, 220, 440)
        b = compare_octave((self.lo+self.hi)*1e-12, self.hi*1e-12, 440, 220)
        for k in a["vocal"]:
            self.assertAlmostEqual(a["vocal"][k], b["vocal"][k], places=12)

    def test_mixed(self):
        r = compare_octave(self.lo+self.hi, self.lo, 220, 440)["vocal"]
        self.assertGreater(r["shared_even_fraction"], .4)
        self.assertGreater(r["incremental_odd_fraction"], .4)
        self.assertLess(r["unexplained_fraction"], 1e-10)
        self.assertAlmostEqual(sum(r.values()), 1)

    def test_detune(self):
        r = compare_octave(self.lo, self.hi, 220, 445)
        self.assertGreater(r["upper_detuning_cents"], 0)
        self.assertEqual(r["reported_upper_hz"], 445)
        self.assertIsNone(r["selected_f0"])

    def test_silence_and_constant(self):
        r = compare_octave(np.zeros(2048), np.ones(2048), 220, 440)
        for key in ("vocal", "residual"):
            self.assertTrue(all(v is None for v in r[key].values()))

    def test_invalid(self):
        for a, b, x, y in [(self.lo, self.hi, 220, 330), (self.lo, self.hi, 0, 440),
                            (self.lo[:10], self.hi, 220, 440), (self.lo*np.nan, self.hi, 220, 440)]:
            with self.assertRaises(ValueError):
                compare_octave(a, b, x, y)
