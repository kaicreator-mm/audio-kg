import unittest
import numpy as np
from music_algorithms.acoustic_frames import measure
class AcousticFrames(unittest.TestCase):
    def test_native_values_and_tail(self):
        x=np.zeros((16001,2),dtype="<f4");x[:8000]=.5;x[8000:16000,0]=2
        z=measure(x,8000)
        np.testing.assert_array_equal(z["start_frame"],[0,8000,16000])
        np.testing.assert_array_equal(z["end_frame"],[8000,16000,16001])
        np.testing.assert_allclose(z["rms_linear"],[.5,np.sqrt(2),0])
        np.testing.assert_array_equal(z["peak_linear"],[.5,2,0])
        np.testing.assert_array_equal(z["samples_above_full_scale"],[0,8000,0])
        with self.assertRaises(ValueError):measure(x,100)
if __name__=="__main__":unittest.main()
