import unittest
import numpy as np
from music_algorithms.pitch import pitch_diagnostic
from music_algorithms.timbre import frequency_group_descriptor,harmonic_envelope

class PitchTimbre(unittest.TestCase):
    def test_pitch_input_and_silence(self):
        t=np.arange(16000)/16000
        x=np.sin(2*np.pi*220*t)+.25*np.sin(2*np.pi*440*t)
        self.assertEqual(pitch_diagnostic(x,16000,220)["f0"],220)
        self.assertEqual(pitch_diagnostic(np.zeros(16000),16000,220)["reason"],"SILENCE")
        self.assertFalse(pitch_diagnostic(x,16000,None)["accepted"])
        with self.assertRaises(ValueError):pitch_diagnostic(x[:,None],16000,220)
    def test_historical_formula_parity(self):
        t=np.arange(16000)/16000
        f=196.
        x=np.sin(2*np.pi*f*t)+.3*np.sin(4*np.pi*f*t)+.1*np.sin(6*np.pi*f*t)
        y=x[:2048]*np.hanning(2048)
        base=np.array([np.log1p(v.mean()) for v in np.array_split(np.abs(np.fft.rfft(y))**2,24)])
        np.testing.assert_array_equal(frequency_group_descriptor(x),base)
        spectrum=np.abs(np.fft.rfft(x*np.hanning(len(x))))
        h=np.arange(1,int(4000/f)+1)*f;rad=max(1,int(.03*f))
        a=np.array([spectrum[max(0,round(k)-rad):round(k)+rad+1].max() for k in h])
        expected=np.interp(np.linspace(300,3000,24),h,np.log(np.maximum(a,1e-12)));expected-=expected.mean()
        np.testing.assert_array_equal(harmonic_envelope(x,16000,f),expected)
        self.assertIsNone(harmonic_envelope(x,16000,None))
        with self.assertRaises(ValueError):harmonic_envelope(x,22050,f)
if __name__=="__main__":unittest.main()
