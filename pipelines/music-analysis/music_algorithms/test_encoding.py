import io,unittest,wave
import numpy as np
from music_algorithms.encoding import encode_pcm16

class Encoding(unittest.TestCase):
    def test_actual_samples_and_limits(self):
        x=np.array([[-1.25,1.25],[-1.,1.],[-.5,.5],[.5/32768,1.5/32768],[.99999,0]],dtype="<f4")
        raw,method=encode_pcm16(x,16000,max_bytes=64)
        self.assertEqual(len(raw),64)
        self.assertEqual(method["clipped_samples"],4)
        with wave.open(io.BytesIO(raw),"rb") as f:
            self.assertEqual((f.getframerate(),f.getnframes(),f.getnchannels()),(16000,5,2))
            np.testing.assert_array_equal(np.frombuffer(f.readframes(5),dtype="<i2").reshape(-1,2),
                [[-32768,32767],[-32768,32767],[-16384,16384],[0,2],[32767,0]])
        with self.assertRaisesRegex(ValueError,"byte bound"):encode_pcm16(x,16000,max_bytes=63)
        with self.assertRaisesRegex(ValueError,"PCM geometry"):encode_pcm16(np.array([[np.nan]],dtype="<f4"),16000)
if __name__=="__main__":unittest.main()
