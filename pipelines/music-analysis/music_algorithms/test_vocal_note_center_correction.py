import unittest
import numpy as np
from scipy.signal import hilbert
from .vocal_note_center_correction import plan_center,correct_center,track_epochs

def witness(kind):
    t=np.arange(96000)/48000
    cents=35*np.sin(2*np.pi*5*t) if kind=="vibrato" else 65*(t-1)
    ref=220*2**(cents/1200)
    det=ref*2**(50/1200)
    phase=np.cumsum(det)/48000
    x=(.3*np.cos(2*np.pi*phase)).astype("<f4")
    marks=np.flatnonzero(np.diff(np.floor(phase))>0)+1
    marks=marks[(marks>=24000)&(marks<72000)]
    a,b=int(marks[1]),int(marks[-2])
    y,q=correct_center(x,marks,det[a:b],float(np.exp(np.median(np.log(ref[a:b])))),explicit_dev=True)
    if q["plan"]["state"]!="EXPLICIT_CENTER_CORRECTION_DEV":raise AssertionError(q)
    ph=np.unwrap(np.angle(hilbert(y.astype(float))))/(2*np.pi)
    ticks=np.arange(a+4800,b-4800,480)
    est=(ph[ticks+480]-ph[ticks-480])*50
    expected=np.array([np.mean(ref[k-479:k+481]) for k in ticks])
    e=1200*np.log2(est/expected)
    rmse=float(np.sqrt(np.mean((e-np.median(e))**2)))
    return x,y,q,float(np.median(np.abs(e))),rmse

class NoteCenterTests(unittest.TestCase):
    def test_plan(self):
        for c in (-50,50):
            p=plan_center(np.full(30,220*2**(c/1200)),220)
            self.assertEqual(p["cents"],-c)
        self.assertEqual(plan_center(np.full(30,220),220)["state"],"NO_CHANGE")
        self.assertEqual(plan_center(np.full(30,230),220)["state"],"ABSTAIN_UNQUALIFIED_OFFSET")
        self.assertEqual(plan_center(np.r_[np.full(29,220),0],220)["state"],"ABSTAIN_UNVOICED_OR_INVALID")
        self.assertEqual(plan_center(np.full(30,220),None)["state"],"ABSTAIN_TARGET_REQUIRED")
    def test_default_and_invalid(self):
        x=np.zeros(48000,dtype="<f4")
        y,q=correct_center(x,None,np.full(30,220),220)
        np.testing.assert_array_equal(y,x)
        self.assertEqual(q["render"]["route"],"NO_CHANGE")
        with self.assertRaises(ValueError):
            correct_center(x,None,np.full(30,220*2**(50/1200)),220)
        self.assertIsNone(track_epochs(x,np.array([[0,220],[48000,220]]),100,47000))
    def test_controlled_vibrato_and_glide(self):
        for kind in ("vibrato","glide"):
            x,y,q,e,r=witness(kind); a,b=q["render"]["start"],q["render"]["stop"]
            print("CONTROL",kind,e,r,flush=True)
            self.assertEqual(len(x),len(y))
            np.testing.assert_array_equal(x[:a],y[:a]);np.testing.assert_array_equal(x[b:],y[b:])
            self.assertEqual(x[a],y[a]);self.assertEqual(x[b-1],y[b-1])
            self.assertLessEqual(e,12)
            self.assertLessEqual(r,15)
