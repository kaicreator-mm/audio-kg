import unittest,copy
import numpy as np
from v02_r31_role_consumer import prepare_role,sha
class RoleConsumerTests(unittest.TestCase):
    def setUp(self):
        self.raw=np.zeros((44100,2),dtype="<f4").tobytes()
        self.w={"source_sha256":"a"*64,"native_rate":48000,"source_frames":96000,"clock_receipt_sha256":"b"*64,"request_sha256":"c"*64}
        self.r={"clip":{"id":"x","source_sha256":"a"*64,"native_frames":[0,48000]},"separation":{"vocals_sha256":sha(self.raw),"residual_sha256":sha(self.raw)}}
    def call(self):return prepare_role(self.r,"vocals",self.raw,self.w,"d"*64)
    def test_prepare(self):
        y,b,m=self.call();self.assertEqual(len(y),16000);self.assertEqual(b["pcm_sha256"],sha(y.tobytes()))
    def test_digest(self):
        self.r["separation"]["vocals_sha256"]="e"*64
        with self.assertRaises(ValueError):self.call()
    def test_geometry(self):
        self.raw=self.raw[:-4]
        with self.assertRaises(ValueError):self.call()
    def test_source(self):
        self.w["source_sha256"]="e"*64
        with self.assertRaises(ValueError):self.call()
    def test_clock(self):
        self.r["clip"]["native_frames"]=[48000,144000]
        with self.assertRaises(ValueError):self.call()
    def test_nonfinite(self):
        x=np.zeros((44100,2),dtype="<f4");x[0,0]=np.nan;self.raw=x.tobytes();self.r["separation"]["vocals_sha256"]=sha(self.raw)
        with self.assertRaises(ValueError):self.call()
