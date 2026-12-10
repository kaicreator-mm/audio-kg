import unittest
from unittest.mock import patch
import numpy as np
from scipy.ndimage import uniform_filter1d
from .vocal_temporal_composition import execute_timing,mapped_positions,digest

def fixture():
    t=np.arange(96000)/48000
    x=((.06+.3*np.exp(-.5*((t-1)/.035)**2))*np.cos(2*np.pi*200*t)).astype("<f4")
    p=dict(route="DEV_REFERENCE_ENVELOPE_COMPENSATION",output_sha256=digest(x),reference_sha256=digest(x),frames=len(x),start=24000,stop=72000)
    kw=dict(reference=x,expected_input_sha256=digest(x),expected_reference_sha256=digest(x),parent_receipt=p,explicit_dev=True)
    return x,kw
class TemporalCompositionTests(unittest.TestCase):
    def test_actual_map(self):
        x,kw=fixture();y,q=execute_timing(x,**kw)
        self.assertEqual(q["state"],"RENDERED_DEV_CANDIDATE");self.assertFalse(q["publishable_candidate"])
        self.assertEqual(len(x),len(y));np.testing.assert_array_equal(x[:24000],y[:24000]);np.testing.assert_array_equal(x[72000:],y[72000:])
        peak=int(np.argmax(uniform_filter1d(y.astype(float)**2,960)))
        v=y[28800:67200];f=np.fft.rfftfreq(len(v),1/48000)
        hz=f[np.argmax(abs(np.fft.rfft(v*np.hanning(len(v)))))]
        err=abs(1200*np.log2(hz/200))
        bind=dict(output_sha256=digest(y),reference_sha256=digest(x),time_map_sha256=q["time_map_sha256"])
        ticks=np.arange(0,len(x)+1,137);m=mapped_positions(ticks,q,**bind)
        roundtrip=mapped_positions(m,q,**bind,direction="source_to_output")
        rte=float(np.max(abs(roundtrip-ticks)))
        print("CONTROL_TEMPORAL",abs(peak-49920),err,rte,flush=True)
        self.assertLessEqual(abs(peak-49920),720);self.assertLessEqual(err,10);self.assertLessEqual(rte,1)
        self.assertEqual(mapped_positions([49920],q,**bind)[0],48000)
        for k,v in (("output_sha256",digest(x)),("reference_sha256","bad"),("time_map_sha256","bad")):
            with self.assertRaises(ValueError):mapped_positions(ticks,q,**dict(bind,**{k:v}))
    def test_stale_and_bypass(self):
        x,kw=fixture()
        for k in ({},dict(kw,expected_input_sha256="bad"),dict(kw,expected_reference_sha256="bad"),dict(kw,parent_receipt=dict(kw["parent_receipt"],output_sha256="bad"))):
            y,q=execute_timing(x,**k);np.testing.assert_array_equal(y,x);self.assertFalse(q["publishable_candidate"])
            self.assertIn(q["state"],("NO_CHANGE","REJECTED"))
    def test_rollback(self):
        x,kw=fixture();pin=digest(x)
        with patch("music_algorithms.vocal_temporal_composition.edit_local_timing",side_effect=ValueError("injected")):
            y,q=execute_timing(x,**kw)
        self.assertEqual(q["state"],"ROLLED_BACK");np.testing.assert_array_equal(y,x);self.assertEqual(digest(x),pin)
