import unittest
import numpy as np
from music_algorithms.channel import mean_mono
class Channel(unittest.TestCase):
    def test_phase_cancellation_and_mono(self):
        x=np.array([.25,-.5,.75],dtype="<f4")
        y,m=mean_mono(np.stack([x,x],axis=1))
        np.testing.assert_array_equal(x,y);self.assertEqual(m["retained_energy_ratio"],1.)
        y,m=mean_mono(np.stack([x,-x],axis=1))
        np.testing.assert_array_equal(y,np.zeros_like(x));self.assertEqual(m["retained_energy_ratio"],0.)
        self.assertIsNone(mean_mono(np.zeros((3,1),dtype="<f4"))[1]["retained_energy_ratio"])
        with self.assertRaises(ValueError):mean_mono(x)
if __name__=="__main__":unittest.main()
