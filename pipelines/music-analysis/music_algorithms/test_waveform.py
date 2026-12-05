import unittest
import numpy as np
from music_algorithms.waveform import describe
class Waveform(unittest.TestCase):
    def test_known_values(self):
        x=np.array([[0.,1.],[-2.,1.]],dtype=np.float32)
        z=describe(x)
        self.assertEqual(z["peak"],2.)
        self.assertAlmostEqual(z["rms"],np.sqrt(1.5))
        self.assertEqual(z["above_full_scale"],1)
        self.assertEqual(z["sample_values"],4)
        with self.assertRaises(ValueError):describe(np.array([[np.nan]]))
if __name__=="__main__":unittest.main()
