import unittest
from unittest.mock import patch
import numpy as np
from .vocal_dev_composition import execute,digest,RECIPE,fixed_runs,REFLECTIONS

def fixture():
    t=np.arange(144000)/48000
    x=(.17*np.sin(2*np.pi*220*t)+.06*np.sin(2*np.pi*441*t)).astype("<f4")
    z=x.astype(float).copy()
    for d,g in REFLECTIONS:z[d:]+=g*x[:-d].astype(float)
    z=z.astype("<f4");runs=fixed_runs(len(z))
    for a,b in runs:z[a:b]=np.where(z[a:b]>=0,-.7,.7)
    return x,z,runs

class CompositionTests(unittest.TestCase):
    def test_actual_chain(self):
        x,z,runs=fixture();y,p,q=execute(z,expected_input_sha256=digest(z),recipe=RECIPE,click_runs=runs,explicit_dev=True)
        self.assertEqual(q["state"],"RENDERED_DEV_CANDIDATE");self.assertFalse(q["publishable_candidate"])
        e=lambda v:np.mean((v.astype(float)-x.astype(float))**2)
        db=10*np.log10(e(z)/max(e(p),1e-30));print("CONTROL_COMPOSE",db,flush=True)
        self.assertGreaterEqual(db,20);self.assertEqual(len(y),len(z));self.assertEqual(len(p),len(z))
        self.assertEqual(q["stages"][0]["input_sha256"],digest(z))
        for a,b in zip(q["stages"],q["stages"][1:]):self.assertEqual(a["output_sha256"],b["input_sha256"])
        self.assertEqual(q["stages"][1]["output_sha256"],digest(p));self.assertEqual(q["stages"][2]["output_sha256"],digest(y))
    def test_bypass_and_rejection(self):
        _,z,r=fixture()
        for kw in ({},{"recipe":RECIPE,"expected_input_sha256":"bad","explicit_dev":True},{"recipe":["vocal"],"expected_input_sha256":digest(z),"explicit_dev":True}):
            y,p,q=execute(z,**kw);self.assertIsNone(p);np.testing.assert_array_equal(y,z);self.assertEqual(q["stages"],[])
        y,p,q=execute(z,recipe=RECIPE,expected_input_sha256=digest(z),click_runs=[],explicit_dev=True)
        self.assertEqual(q["state"],"ROLLED_BACK");np.testing.assert_array_equal(y,z)
    def test_rollback(self):
        _,z,r=fixture();before=digest(z)
        with patch("music_algorithms.vocal_dev_composition.cancel_reflections",side_effect=ValueError("injected failure")):
            y,p,q=execute(z,recipe=RECIPE,expected_input_sha256=before,click_runs=r,explicit_dev=True)
        self.assertEqual(q["state"],"ROLLED_BACK");self.assertIsNone(p);self.assertEqual(q["stages"],[])
        np.testing.assert_array_equal(y,z);self.assertEqual(digest(z),before)
