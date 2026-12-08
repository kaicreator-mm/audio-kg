import unittest
from v02_batch_clock_worker import scope,supported,bound
class Tests(unittest.TestCase):
    def fixture(self):
        m=dict(batch="E09",runtime="NOT_ADMITTED",final_access=0,acceptedClaims=0,members=[dict(ordinal=i,source_sha256=str(i)) for i in range(1,21)])
        a=dict(batch="E09",scope="A02_NATIVE_CLOCK_ONLY",execution_authorized=True,membership_sha256="a"*64,comment_id=1,source_root="/mnt/e/Music/MM",acceptedClaims=0)
        z=dict(format="audio-kg-v02-r1-clock-request/2",batch="E09",ordinal=2,final_access=0,membership_sha256="a"*64,admission_comment=1,row=dict(source_sha256="2"))
        return z,m,a
    def test_scope(self):scope(*self.fixture())
    def test_denial(self):
        z,m,a=self.fixture()
        for bad in (dict(a,execution_authorized=False),dict(a,batch="E08"),dict(a,scope="FEATURES"),dict(a,membership_sha256="b"*64)):
            with self.assertRaises(ValueError):scope(z,m,bad)
    def test_member(self):
        z,m,a=self.fixture()
        with self.assertRaises(ValueError):scope(dict(z,ordinal=3),m,a)
        m["members"][0]=m["members"][1]
        with self.assertRaises(ValueError):scope(z,m,a)
    def test_geometry(self):
        self.assertTrue(supported(dict(rate=44100,channels=2,duration_metadata_seconds=180)))
        self.assertFalse(supported(dict(rate=96000,channels=2,duration_metadata_seconds=180)))
        self.assertTrue(bound(dict(sample_rate_hz=44100,frame_count=44100*180,source_channels=2)))
        self.assertFalse(bound(dict(sample_rate_hz=48000,frame_count=48000*360,source_channels=2)))
