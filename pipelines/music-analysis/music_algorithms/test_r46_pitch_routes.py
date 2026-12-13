import unittest
from unittest.mock import patch
import numpy as np
from .r46_pitch_routes import compare_generated, final_guard
from .test_r46_pitch_observe import fixture, measured_contour

class RouteTests(unittest.TestCase):
    def test_actual_comparison(self):
        for offset in (25,-25,40,-40):
            with self.subTest(offset=offset):
                x=fixture(offset)
                y,r=compare_generated(x,4800,43200,220,editable=(4800,43200),protected=((0,4800),(43200,48000)),generated_dev=True)
                self.assertEqual(r["state"],"RENDERED_GENERATED",r)
                self.assertEqual(r["selected"],"FRACTIONAL_PSOLA")
                self.assertLess(abs(measured_contour(y)[0]),5)
                self.assertEqual(x[:4800].tobytes(),y[:4800].tobytes())
                self.assertEqual(x[43200:].tobytes(),y[43200:].tobytes())
                print("route",offset,r["primary_guard"],r["challenger"])
    def test_no_installed_challenger(self):
        x=fixture(25)
        with patch("music_algorithms.r46_pitch_routes.shutil.which",return_value=None):
            y,r=compare_generated(x,4800,43200,220,editable=(4800,43200),generated_dev=True)
        self.assertEqual(r["challenger"]["state"],"UNAVAILABLE")
    def test_geometry(self):
        x=fixture()
        self.assertEqual(final_guard(x,x[:-1],(4800,43200))["reason"],"GEOMETRY")
    def test_outside(self):
        x=fixture();y=x.copy();y[0]=0
        self.assertEqual(final_guard(x,y,(4800,43200))["reason"],"OUTSIDE_SUPPORT")
    def test_protected(self):
        x=fixture();y=x.copy();y[20000]=0
        self.assertEqual(final_guard(x,y,(4800,43200),((20000,21000),))["reason"],"PROTECTED_CHANGED")
    def test_peak(self):
        x=fixture();y=x.copy();y[20000:20003]=1.2
        self.assertEqual(final_guard(x,y,(4800,43200))["reason"],"OVERSAMPLED_PEAK")
    def test_scope(self):
        x=fixture()
        y,r=compare_generated(x,4800,43200,220,editable=(4800,43200))
        self.assertEqual(r["reason"],"GENERATED_SCOPE_REQUIRED")
        self.assertEqual(x.tobytes(),y.tobytes())

if __name__=="__main__":
    unittest.main()
