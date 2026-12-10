import unittest
from unittest.mock import patch
import numpy as np
from . import vocal_pitch_dev_admission as g

class DevAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros(4800, dtype="<f4")

    @patch.object(g, "render")
    def test_default_bypass(self, r):
        y, q = g.render_dev_fixture(self.x)
        np.testing.assert_array_equal(y, self.x)
        self.assertIsNot(y, self.x)
        self.assertEqual(q["route"], "NO_CHANGE")
        r.assert_not_called()

    @patch.object(g, "render")
    def test_reject_unqualified_inputs(self, r):
        for v in (True, np.bool_(True), 25, 100, float("nan"), "50"):
            with self.assertRaises(ValueError):
                g.render_dev_fixture(self.x, v, explicit_dev_admission=True)
        for a in (False, 1, None):
            with self.assertRaises(ValueError):
                g.render_dev_fixture(self.x, 50, explicit_dev_admission=a)
        with self.assertRaises(ValueError):
            g.render_dev_fixture(self.x, 50, explicit_dev_admission=True)
        r.assert_not_called()

    @patch.object(g, "render")
    def test_explicit_only_no_implicit_fallback(self, r):
        import hashlib
        h = hashlib.sha256(self.x.tobytes()).hexdigest()
        with patch.dict(g._FIXTURES, {h: 50}):
            r.return_value = (self.x.copy(), {"route": "fixture"})
            g.render_dev_fixture(self.x, 50, explicit_dev_admission=True)
            r.assert_called_once_with(self.x, 50, method="resample_atempo", preserve_formants=False)
            with self.assertRaises(ValueError):
                g.render_dev_fixture(self.x, -50, explicit_dev_admission=True)
            r.side_effect = RuntimeError("renderer failed")
            with self.assertRaises(RuntimeError):
                g.render_dev_fixture(self.x, 50, explicit_dev_admission=True)
            self.assertEqual(r.call_count, 2)

    def test_invalid_pcm(self):
        for x in (self.x.astype("float64"), self.x[:5], self.x.reshape(-1, 1), np.full(4800, np.nan, dtype="<f4")):
            with self.assertRaises(ValueError):
                g.render_dev_fixture(x)
