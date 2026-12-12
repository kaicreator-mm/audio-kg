"""Focused receipt regression, using the actual pinned evaluator modules."""
import unittest
from unittest.mock import patch
import numpy as np
import r43_f10_matched as m


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        t = np.arange(8192) / 48000
        self.d = (.2 * np.sin(2*np.pi*220*t)).astype('<f4')
        self.o = (.1 * np.sin(2*np.pi*311*t)).astype('<f4')
        self.f = self.d + .25*self.o
        self.c = self.f.copy()
        self.support = (1024, 7168)

    def run_pair(self):
        return m.measure_matched(self.d, self.o, self.f, self.c, self.support,
                                 expected_frozen_sha256=m._sha(self.f))

    def mutate(self, stem, harm):
        e, h = m.stem_metrics.measure, m.harm_metrics.measure
        def ev(*a, **kw):
            r = e(*a, **kw); stem(r); return r
        def ah(*a, **kw):
            r = h(*a, **kw); harm(r); return r
        with patch.object(m.stem_metrics, 'measure', ev), patch.object(m.harm_metrics, 'measure', ah):
            with self.assertRaises(ValueError):
                self.run_pair()

    def test_correlated_counts(self):
        for value in (0, 2048.0, True, -1):
            with self.subTest(value=value):
                self.mutate(lambda r: r.update(outside_frames=value),
                            lambda r: r.update(outside_frames=value))

    def test_missing_receipts(self):
        for key in ('pcm_sha256', 'outside_frames', 'baseline', 'quality'):
            with self.subTest(key=key):
                self.mutate(lambda r: r.pop(key), lambda r: None)
        self.mutate(lambda r: None, lambda r: r.pop('candidate'))

    def test_exterior_and_scope(self):
        self.mutate(lambda r: r.update(outside_exact=False), lambda r: None)
        self.mutate(lambda r: None, lambda r: r.update(outside_byte_exact=False))
        self.mutate(lambda r: r.update(execution_authority=True), lambda r: None)
        self.mutate(lambda r: None, lambda r: r.update(quality='PASS'))

    def test_signed_zero_and_valid_pair(self):
        self.f[0] = 0.; self.c[0] = -0.
        r = self.run_pair()
        self.assertEqual(r['exterior'], dict(numeric_exact=True, byte_exact=False, outside_frames=2048))
        self.assertTrue(all(r['reconciliation'].values()))
        self.assertFalse(r['execution_authority'])
        self.c[1] += .01
        self.assertFalse(self.run_pair()['exterior']['numeric_exact'])


if __name__ == '__main__':
    unittest.main()
