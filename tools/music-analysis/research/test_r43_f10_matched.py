"""Actual numeric unit tests for the F10 matched-pair evaluator composition."""
import unittest
import numpy as np
from r43_f10_matched import measure_matched, _sha


def harmonic(n, f0, amp=.2, phase=0.0):
    t = np.arange(n) / 48000
    return (amp * np.cos(2 * np.pi * f0 * t + phase)
            + .05 * np.cos(4 * np.pi * f0 * t + .3)).astype('<f4')


S = (1024, 11264)
N = 12288


def base_fixtures():
    d = harmonic(N, 220.0)
    o = harmonic(N, 311.13, amp=.15, phase=.7)   # low-correlation identifiable other
    fz = (d + .25 * o).astype('<f4')             # frozen baseline carries leakage
    return d, o, fz


def run(d, o, fz, c, sup=S):
    return measure_matched(d, o, fz, c, sup, expected_frozen_sha256=_sha(fz))


class MatchedEval(unittest.TestCase):
    def test_leakage_reduction_vs_polarity_and_dc_harm(self):
        d, o, fz = base_fixtures()
        good = (d + .04 * o).astype('<f4')                   # leakage reduced
        flip = (-d + .04 * o).astype('<f4')                  # polarity flip: SI-SDR hides it
        dc = (d + .04 * o + .08).astype('<f4')               # DC harm added
        rg = run(d, o, fz, good)
        rf = run(d, o, fz, flip)
        rd = run(d, o, fz, dc)
        # good: positive SI-SDR gain, positive attenuation, sane signed gain
        self.assertGreater(rg['si_sdr_metrics']['si_sdr_gain_db'], 3.0)
        self.assertGreater(rg['si_sdr_metrics']['leakage_attenuation']['db'], 3.0)
        self.assertLess(abs(rg['si_sdr_metrics']['candidate']['target_gain'] - 1.0), .05)
        # polarity flip: SI-SDR gain nearly identical to good (scale-invariant hides it)...
        self.assertGreater(rf['si_sdr_metrics']['si_sdr_gain_db'], 3.0)
        # ...but signed target gain exposes the flip.
        self.assertLess(rf['si_sdr_metrics']['candidate']['target_gain'], -0.9)
        self.assertGreater(rf['si_sdr_metrics']['candidate']['target_gain_error'], 1.9)
        # DC harm: sample DC diagnostic exposes directly; SI-SDR alone understates.
        self.assertGreater(abs(rd['peak_dc_metrics']['candidate']['dc_signed']), .07)
        self.assertLess(abs(rd['si_sdr_metrics']['candidate']['target_gain'] - 1.0), .05)
        # reconciliation across receipts for the good pair
        self.assertTrue(all(rg['reconciliation'].values()))
        self.assertEqual(rg['binding']['component_sha256']['frozen'], _sha(fz))
        self.assertFalse(rg['binding']['snapshot_writeable']['dry'])
        self.assertEqual(rg['states']['reference_state'], 'IDENTIFIABLE')

    def test_nonidentifiable_reference(self):
        d, o, fz = base_fixtures()
        r = run(d, d, fz, d)                                 # other collinear with dry
        self.assertEqual(r['states']['reference_state'], 'NONIDENTIFIABLE')
        self.assertIsNone(r['si_sdr_metrics']['candidate']['target_gain'])
        self.assertEqual(r['si_sdr_metrics']['leakage_attenuation']['state'], 'NONIDENTIFIABLE')
        # peak/DC family still fully measured
        self.assertIn('dc_signed', r['peak_dc_metrics']['candidate'])

    def test_wrong_digest_rejected(self):
        d, o, fz = base_fixtures()
        with self.assertRaises(ValueError):
            measure_matched(d, o, fz, d, S, expected_frozen_sha256='0' * 64)
        with self.assertRaises(ValueError):
            measure_matched(d, o, fz, fz, S, expected_frozen_sha256=_sha(d))

    def test_signed_zero_exterior_distinction(self):
        d, o, fz = base_fixtures()
        fz[0] = 0.0                                          # exterior sample, exact zero
        c = fz.copy()
        c[0] = -0.0                                          # numeric-equal, byte-different
        r = run(d, o, fz, c)
        self.assertTrue(r['exterior']['numeric_exact'])
        self.assertFalse(r['exterior']['byte_exact'])
        self.assertEqual(r['states']['perfect_scale_samples_candidate'],
                         r['peak_dc_metrics']['candidate']['full_scale_samples'])

    def test_inconsistency_rejections(self):
        d, o, fz = base_fixtures()
        for sup in ((0, 1023), (0, 5000, 9), 'x', (0, N + 1)):
            with self.assertRaises(ValueError):
                run(d, o, fz, d, sup)
        with self.assertRaises(ValueError):
            measure_matched(d, o[:-1], fz[:-1], d[:-1], S, expected_frozen_sha256=_sha(fz[:-1]))
        with self.assertRaises(ValueError):
            measure_matched(d, o, fz, np.full(N, np.nan, dtype='<f4'), S,
                            expected_frozen_sha256=_sha(fz))
        r = run(d, o, fz, d)
        self.assertEqual(r['quality'], 'NOT_ASSESSED')
        self.assertFalse(r['execution_authority'])
        self.assertFalse(r['estimated_stem_is_truth'])
        self.assertFalse(r['automatic_harm_threshold'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
