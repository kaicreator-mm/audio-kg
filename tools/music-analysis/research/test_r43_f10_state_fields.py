"""Focused consumed-state validation against the real metric functions."""
import unittest
from unittest.mock import patch
import numpy as np
import r43_f10_matched as m


class StateFields(unittest.TestCase):
    def setUp(self):
        t = np.arange(8192) / 48000
        self.d = (.2 * np.sin(2*np.pi*220*t)).astype('<f4')
        self.o = (.1 * np.sin(2*np.pi*311*t)).astype('<f4')
        self.f = self.d + .25*self.o
        self.c = self.f.copy()
        self.s = (1024, 7168)

    def run_pair(self):
        return m.measure_matched(self.d, self.o, self.f, self.c, self.s,
                                 expected_frozen_sha256=m._sha(self.f))

    def reject(self, module, path, value):
        real = module.measure
        def corrupt(*args, **kwargs):
            receipt = real(*args, **kwargs)
            node = receipt
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = value
            return receipt
        with patch.object(module, 'measure', corrupt):
            with self.assertRaises(ValueError):
                self.run_pair()

    def test_reference_ratio(self):
        for path, value in [(('reference_state',), None), (('reference_state',), 'UNKNOWN'),
                            (('singular_ratio',), 'not-a-number'), (('singular_ratio',), True),
                            (('singular_ratio',), float('nan')), (('singular_ratio',), -1),
                            (('singular_ratio',), 1.1), (('singular_ratio',), .01),
                            (('singular_ratio',), None)]:
            with self.subTest(path=path, value=value):
                self.reject(m.stem_metrics, path, value)

    def test_sdr_and_attenuation(self):
        for arm in ('baseline', 'candidate'):
            for v in (123, 'INVALID'):
                with self.subTest(arm=arm, value=v):
                    self.reject(m.stem_metrics, (arm, 'si_sdr', 'state'), v)
        for v in ([], 'INVALID', 'NONIDENTIFIABLE'):
            with self.subTest(value=v):
                self.reject(m.stem_metrics, ('leakage_attenuation', 'state'), v)

    def test_count_and_hash(self):
        for v in ('not-a-count', True, 1.0, -1, 6145):
            with self.subTest(value=v):
                self.reject(m.harm_metrics, ('candidate', 'full_scale_samples'), v)
        self.reject(m.stem_metrics, ('pcm_sha256', 'other'), None)
        self.reject(m.harm_metrics, ('quality',), None)

    def test_valid_state_boundaries(self):
        self.assertEqual(self.run_pair()['states']['reference_state'], 'IDENTIFIABLE')
        original = self.o.copy()
        self.o = self.d.copy()
        self.assertEqual(self.run_pair()['states']['reference_state'], 'NONIDENTIFIABLE')
        self.o = np.zeros_like(self.d)
        self.assertIsNone(self.run_pair()['states']['identifiability_ratio'])
        self.assertEqual(self.run_pair()['states']['reference_state'], 'SILENT_OTHER')
        self.o = original
        self.c = self.d.copy()
        self.assertEqual(self.run_pair()['states']['si_sdr_candidate_state'], 'PERFECT_SCALE_MATCH')
        self.c = np.zeros_like(self.d)
        self.assertEqual(self.run_pair()['states']['si_sdr_candidate_state'], 'SILENT_ESTIMATE')
        self.d = np.zeros_like(self.d)
        self.assertEqual(self.run_pair()['states']['reference_state'], 'SILENT_TARGET')


if __name__ == '__main__':
    unittest.main()
