import unittest
import numpy as np
from .vocal_tf import analyze
from .vocal_harmonic_nmf import dictionary,fit

class TFTests(unittest.TestCase):
    def test_tone(self):
        t=np.arange(4096)/16000
        z=analyze(np.sin(2*np.pi*443.2*t))
        k=np.argmax(abs(z["stft"]),axis=1)
        np.testing.assert_allclose(z["frequency_hz"][np.arange(len(k)),k],443.2,atol=.2)
    def test_centered_squeeze_noise(self):
        t=np.arange(16000)/16000
        x=np.sin(2*np.pi*443.2*t)
        n=np.random.default_rng(379).normal(size=len(t))
        x+=n*np.linalg.norm(x)/np.linalg.norm(n)*.1
        z=analyze(x)
        f=np.argmax(abs(z["frequency_squeezed"]),axis=1)*16000/1024
        self.assertLess(np.mean(abs(f-443.2)),8)
    def test_power(self):
        z=analyze(np.random.default_rng(13).normal(size=4096))
        self.assertAlmostEqual(z["power_reassigned"].sum()/z["selected_power"],1,places=12)
        self.assertLessEqual(z["selected_power"],z["total_power"])
    def test_silence(self):
        z=analyze(np.zeros(4096))
        self.assertFalse(z["valid"].any())
        self.assertEqual(z["selected_power"],0)
    def test_time(self):
        x=np.zeros(4096);x[800]=1
        z=analyze(x)
        np.testing.assert_allclose(z["time_seconds"][z["valid"]],800/16000,atol=1e-10)
    def test_gain(self):
        x=np.sin(2*np.pi*443.2*np.arange(4096)/16000)
        a,b=analyze(x),analyze(x*1e-9)
        np.testing.assert_array_equal(a["valid"],b["valid"])
        np.testing.assert_allclose(a["frequency_hz"],b["frequency_hz"],atol=1e-8,equal_nan=True)
    def test_invalid(self):
        for x in (np.ones(20),np.full(1024,np.nan),np.ones((1024,2))):
            with self.assertRaises(ValueError):analyze(x)

class NMFTests(unittest.TestCase):
    def test_exact_dictionary(self):
        f=[173.,271.,439.]
        d=dictionary(f);truth=np.array([[1.,.4,0.],[0.,.2,1.]])
        r=fit(truth@d.T,f,200)
        np.testing.assert_allclose(r["activations"],truth,atol=.015)
        self.assertLess(r["relative_error"],.01)
    def test_silence(self):
        r=fit(np.zeros((2,513)),[220,440])
        self.assertEqual(r["activations"].sum(),0)
        self.assertIsNone(r["relative_error"])
    def test_gain(self):
        v=np.random.default_rng(11).random((4,513))
        a,b=fit(v,[220,440]),fit(v*1e-9,[220,440])
        np.testing.assert_allclose(a["activations"],b["activations"]*1e9,atol=1e-10)
    def test_invalid(self):
        for f in ([220,220],[10],[np.nan]):
            with self.assertRaises(ValueError):dictionary(f)
        with self.assertRaises(ValueError):fit(-np.ones((2,513)),[220])
