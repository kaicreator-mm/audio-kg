"""Regression for real YIN interpolation outside the declared producer range."""
import unittest
from unittest.mock import patch
import numpy as np
import features
from knowledge_consumption.observation import validate
class PitchBounds(unittest.TestCase):
    def test_actual_out_of_band_like_interpolation(self):
        signal=np.ones(22050*2,dtype=np.float32)
        estimates=np.array([64.853,65.,1200.,1225.,float('nan'),440.,440.,440.,440.,440.])
        energy=np.array([[.1,.1,.1,.1,.1,float('inf'),float('nan'),.0049,.005,.1]])
        with patch('features.decode',return_value=signal),patch('features.librosa.yin',return_value=estimates),patch('features.librosa.feature.rms',return_value=energy):
            p=features.pitch('synthetic')
        self.assertEqual([f[1] for f in p['frames']],[65.,1200.,440.,440.])
        self.assertEqual(len(p['frames']),4)
        validate('vocal_pitch',p,duration=2.)
    def test_no_pitch_fabrication_when_all_invalid(self):
        with patch('features.decode',return_value=np.ones(22050,dtype=np.float32)),patch('features.librosa.yin',return_value=np.array([64.9999,1200.0001])),patch('features.librosa.feature.rms',return_value=np.array([[.1,.1]])):
            p=features.pitch('synthetic')
        self.assertEqual((p['frames'],p['note_candidates'],p['windows']),([],[],[]))
        validate('vocal_pitch',p,duration=1.)
if __name__=='__main__':unittest.main()
