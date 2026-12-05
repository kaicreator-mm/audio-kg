import unittest
import numpy as np
from music_algorithms.accompaniment import estimate

class Accompaniment(unittest.TestCase):
    def test_known_triad_and_abstention(self):
        R=16000;t=np.arange(2*R)/R
        def tones(notes):
            return np.column_stack([sum((.05*np.sin(2*np.pi*440*2**((n-69)/12)*t) for n in notes),np.zeros_like(t))]*2).astype(np.float32)
        for notes,label,low,bass_label in [([60,64,67],"C:maj",48,"C"),([57,60,64],"A:min",45,"A")]:
            z=estimate(tones(notes),R,tones([low]),R)
            self.assertEqual(z["label"],label)
            self.assertEqual(z["bass_pitch_class_candidate"],bass_label)
        self.assertIsNone(estimate(tones([60]),R,tones([48]),R)["label"])
        self.assertIsNone(estimate(tones([]),R,tones([]),R)["label"])
if __name__=="__main__":unittest.main()
