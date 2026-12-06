import json
import math
import unittest
from music_algorithms.vocal_contour import summarize


def window(i, hz):
    a = i*16000
    vals = list(hz)+[None]*(28-len(hz))
    return dict(start_frame=a, end_frame=a+16000, frames=[
        dict(start_frame=a+j*512, end_frame=a+j*512+2048,
             valid=v is not None, f0_hz=v) for j,v in enumerate(vals)])


class VocalContourTest(unittest.TestCase):
    def test_two_notes(self):
        z = summarize([window(0,[220]*5+[440]*4)])
        self.assertEqual([r["midi"] for r in z["notes"]],[57,69])
        self.assertEqual([r["frame_count"] for r in z["notes"]],[5,4])
        self.assertEqual(z["notes"][0]["interval"],[768,3328])
        self.assertAlmostEqual(z["motion"][0]["net_cents"],1200)
        self.assertEqual(z["acceptedClaims"],0)
        json.dumps(z,allow_nan=False)

    def test_unvoiced_gap_and_short_run(self):
        z=summarize([window(0,[220]*3+[None]+[220]*3+[None]+[440]*2)])
        self.assertEqual(len(z["notes"]),2)
        self.assertEqual(z["short_note_frames"],2)
        self.assertEqual(z["voiced_frames"],8)
        self.assertLess(z["notes"][0]["interval"][1],z["notes"][1]["interval"][0])
        self.assertEqual(len(z["motion"]),2)

    def test_no_cross_window_bridge(self):
        z=summarize([window(0,[220]*28),window(1,[220]*28)])
        self.assertEqual(len(z["notes"]),2)
        self.assertEqual(len(z["motion"]),2)
        self.assertLess(z["notes"][0]["interval"][1],z["notes"][1]["interval"][0])

    def test_motion(self):
        hz=[220*2**(v/1200) for v in [0,20,40,60,80]]
        z=summarize([window(0,hz)])
        m=z["motion"][0]
        self.assertAlmostEqual(m["net_cents"],80)
        self.assertAlmostEqual(m["span_cents"],80)
        self.assertAlmostEqual(m["median_absolute_step_cents"],20)

    def test_abstention(self):
        z=summarize([window(0,[])])
        self.assertEqual(z["notes"],[])
        self.assertEqual(z["motion"],[])
        self.assertEqual(z["observations"],28)
        self.assertEqual(z["voiced_frames"],0)

    def test_reject_bad_geometry_and_values(self):
        for field,val in [("start_frame",1),("end_frame",2049),("valid",False),("f0_hz",float("nan")),("f0_hz",1201)]:
            w=window(0,[220]*3)
            w["frames"][0][field]=val
            with self.assertRaises(ValueError): summarize([w])

if __name__=="__main__": unittest.main(verbosity=2)
