import unittest
import librosa
import numpy as np
from music_algorithms.timbre import frequency_group_descriptor
from music_algorithms.voiced_descriptor import select


def mask(x):
    hz, voiced, _ = librosa.pyin(x, sr=16000, fmin=65, fmax=1200,
                                frame_length=2048, hop_length=512, center=False)
    return voiced & np.isfinite(hz)


class VoicedDescriptorTest(unittest.TestCase):
    def setUp(self):
        self.tone = (.2 * np.sin(2*np.pi*220*np.arange(16000)/16000)).astype('<f4')

    def test_leading_silence(self):
        x = self.tone.copy(); x[:4096] = 0
        v = mask(x)
        self.assertGreaterEqual(v.mean(), .5)
        self.assertEqual(np.linalg.norm(frequency_group_descriptor(x)), 0)
        d, (a, b) = select(x, v)
        self.assertGreaterEqual(a, 4096)
        self.assertTrue(v[a//512])
        self.assertEqual(b-a, 2048)
        self.assertGreater(np.linalg.norm(d), 0)
        print('LEADING_SILENCE', int(v.sum()), a, b, float(np.linalg.norm(d)))

    def test_steady_tone(self):
        v = mask(self.tone)
        d, (a, b) = select(self.tone, v)
        np.testing.assert_array_equal(d, frequency_group_descriptor(self.tone[a:b]))
        self.assertTrue(v[a//512])

    def test_trailing_silence(self):
        x = self.tone.copy(); x[-4096:] = 0
        d, (a, b) = select(x, mask(x))
        self.assertLessEqual(b, 16000-4096)
        self.assertGreater(np.linalg.norm(d), 0)

    def test_abstentions(self):
        self.assertEqual(select(self.tone, np.zeros(28, dtype=bool)), (None,None))
        self.assertEqual(select(np.zeros(16000), np.ones(28, dtype=bool)), (None,None))
        v = np.arange(28) < 13
        self.assertEqual(select(self.tone, v), (None,None))

    def test_invalid_geometry(self):
        for x, v in [(self.tone[:-1], np.ones(28,dtype=bool)),
                     (self.tone, np.ones(27,dtype=bool)),
                     (self.tone, np.ones(28,dtype=int))]:
            with self.assertRaises(ValueError):
                select(x, v)


if __name__ == '__main__':
    unittest.main(verbosity=2)
