import unittest
import numpy as np
from music_algorithms.alignment import correlate_channels
class Alignment(unittest.TestCase):
    def test_known_lag_and_silence(self):
        rng=np.random.default_rng(77);x=rng.normal(0,.025,(44100,2))
        for lag in (0,37,-51):
            y=np.roll(x,lag,axis=0)
            rows=correlate_channels(x,y,2205,123)
            self.assertEqual([r["peak_lag_frames"] for r in rows],[lag,lag])
            self.assertTrue(all(r["peak_correlation"]>.99 and r["start_frame"]==123 for r in rows))
        self.assertEqual(correlate_channels(np.zeros_like(x),x,2205),[])
        with self.assertRaises(ValueError):correlate_channels(x,x[:-1],2205)
if __name__=="__main__":unittest.main()
