"""Analytic controls only; actual fixed pYIN and resampling, no audio files."""
import unittest
import numpy as np
from r43_f0_measure import expected_ticks, measure, score


class F0(unittest.TestCase):
    def test_actual_harmonic_and_silence(self):
        t = np.arange(48000) / 48000
        # Harmonic-rich waveform, second harmonic stronger than fundamental.
        x = (.08*np.sin(2*np.pi*220*t)+.3*np.sin(2*np.pi*440*t)
             +.12*np.sin(2*np.pi*660*t)).astype("<f4")
        pcm = np.concatenate([x, np.zeros_like(x)])
        m = measure(pcm, (0, 48000))
        truth = {k: 220 if k < 48000 else 0 for k in m["rows"]}
        s = score(len(pcm), (0, 48000), truth, m["rows"])
        print("NUMERICAL_WITNESS", s, "librosa", m["librosa"])
        self.assertEqual(s["known_voiced"], 28)
        self.assertEqual(s["missed_voiced"], 0)
        self.assertLessEqual(s["complete_voiced_median_cents"], 12)
        self.assertEqual(s["false_voiced"], 0)
        self.assertEqual(s["correct_unvoiced"], 28)
        self.assertEqual(m["truth"], "NOT_ESTABLISHED_BY_ESTIMATOR")

    def test_fixed_denominator(self):
        ticks = expected_ticks(48000, (0,))
        truth = dict.fromkeys(ticks, 220)
        measured = dict.fromkeys(ticks, 220)
        measured[ticks[0]] = None
        s = score(48000, (0,), truth, measured)
        self.assertEqual((s["known_voiced"], s["matched_voiced"], s["missed_voiced"]), (28, 27, 1))
        self.assertEqual(s["observed_median_cents"], 0)
        self.assertIsNone(s["complete_voiced_median_cents"])
        del measured[ticks[0]]
        with self.assertRaises(ValueError):
            score(48000, (0,), truth, measured)

    def test_clock_and_unassessed(self):
        ticks = expected_ticks(96003, (3, 48003))
        self.assertEqual((ticks[0], ticks[28]), (3075, 51075))
        s = score(96003, (3, 48003), dict.fromkeys(ticks), dict.fromkeys(ticks, 220))
        self.assertEqual(s["unassessed"], 56)
        self.assertIsNone(s["observed_median_cents"])
        for starts in ((1,), (0, 47997), (48006,)):
            with self.assertRaises(ValueError):
                expected_ticks(96003, starts)


if __name__ == "__main__":
    unittest.main(verbosity=2)
