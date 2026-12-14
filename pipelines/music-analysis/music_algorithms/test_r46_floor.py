import unittest
import numpy as np
from .r46_section_contrast import sha,canon,clock,render_generated
class FloorTest(unittest.TestCase):
    def fixture(self,level):
        x=np.full((192000,2),.1,dtype="<f4")
        x[96000:144000]=level
        c=dict(rate=48000,clock_id=clock(x,48000),source_sha256=sha(x.tobytes()),baseline=[0,48000],target=[96000,144000],contrast_delta_db=-1.5,protected=[[0,96000],[144000,192000]],role="GENERATED_EXPLICIT_SECTIONS",section_evidence="CALLER_EXPLICIT")
        return x,c
    def test_cross_floor(self):
        x,c=self.fixture(1.1e-5)
        y,r=render_generated(x,c,sha(canon(c)),authorize=lambda *a:True,generated_dev=True)
        self.assertEqual(r["reason"],"LOW_ENERGY_AFTER_RENDER")
        self.assertEqual(y.tobytes(),x.tobytes())
    def test_above_floor(self):
        x,c=self.fixture(2e-5)
        y,r=render_generated(x,c,sha(canon(c)),authorize=lambda *a:True,generated_dev=True)
        self.assertEqual(r["state"],"RENDERED_GENERATED")
        self.assertAlmostEqual(r["contrast_after_db"]-r["contrast_before_db"],-1.5,places=5)
    def test_below_floor(self):
        x,c=self.fixture(.9e-5)
        y,r=render_generated(x,c,sha(canon(c)),authorize=lambda *a:True,generated_dev=True)
        self.assertEqual(r["reason"],"LOW_ENERGY")
        self.assertEqual(y.tobytes(),x.tobytes())
