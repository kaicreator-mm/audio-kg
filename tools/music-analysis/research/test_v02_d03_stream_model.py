import io,hashlib,unittest,numpy as np
from v02_d03_stream_model import read_input
from music_algorithms.resampling import resample_pcm
class Stream(unittest.TestCase):
    def test_exact_stream(self):
        x=np.zeros((352800,2),dtype="<f4");x[1]=[.125,-.25];raw=x.tobytes();h=hashlib.sha256(raw).hexdigest()
        np.testing.assert_array_equal(read_input(io.BytesIO(raw),len(x),h),x)
    def test_truncation_extra_wrong_pin(self):
        raw=bytes(352800*8);h=hashlib.sha256(raw).hexdigest()
        for v,pin in ((raw[:-1],h),(raw+b"x",h),(raw,"0"*64)):
            with self.assertRaisesRegex(ValueError,"bytes/hash"):read_input(io.BytesIO(v),352800,pin)
    def test_bound_and_nonfinite(self):
        with self.assertRaisesRegex(ValueError,"frame bound"):read_input(io.BytesIO(b""),1,"0"*64)
        x=np.zeros((352800,2),dtype="<f4");x[2,0]=np.nan;raw=x.tobytes()
        with self.assertRaisesRegex(ValueError,"nonfinite"):read_input(io.BytesIO(raw),len(x),hashlib.sha256(raw).hexdigest())
    def test_rational_native_geometry(self):
        x=np.zeros((48001,2),dtype="<f4");x[600,0]=.1
        y,m=resample_pcm(x,48000,44100);z,b=resample_pcm(y,44100,48000)
        self.assertEqual((m["up"],m["down"]),(147,160))
        self.assertEqual((b["up"],b["down"]),(160,147))
        self.assertLessEqual(abs(len(z)-len(x)),1)
        self.assertEqual(z.shape[1],2)
