import unittest
import numpy as np
from .r46_pitch_observe import observe_note, render_observed_note

def fixture(offset=50,depth=20,harmonic=.06):
    t=np.arange(48000)/48000
    hz=220*2**((offset+depth*np.sin(2*np.pi*5*t))/1200)
    phase=np.cumsum(hz)/48000
    x=(.4*np.cos(2*np.pi*phase)+harmonic*np.cos(4*np.pi*phase)).astype("<f4")
    return x

def measured_contour(x):
    # Independent positive zero-crossing period estimator on settled interior.
    k=np.flatnonzero((x[:-1]<0)&(x[1:]>=0))
    z=k-x[k]/(x[k+1]-x[k])
    tm=(z[:-1]+z[1:])/2/48000
    f=48000/np.diff(z)
    ok=(tm>.25)&(tm<.75)
    cents=1200*np.log2(f[ok]/220)
    tt=tm[ok]
    coef=np.linalg.lstsq(np.column_stack([np.ones(len(tt)),np.sin(2*np.pi*5*tt),np.cos(2*np.pi*5*tt)]),cents,rcond=None)[0]
    return float(coef[0]),float(np.hypot(coef[1],coef[2]))

class AutomaticPitchTest(unittest.TestCase):
    def test_waveform_observation(self):
        x=fixture()
        o=observe_note(x,4800,43200)
        self.assertEqual(o["state"],"PROPOSAL",o)
        self.assertEqual(o["pitch_rows"][0,0],4800)
        self.assertLess(abs(np.median(1200*np.log2(o["pitch_rows"][:,1]/220))-50),6)
        self.assertGreater(len(o["marks"]),100)
    def test_actual_render_and_vibrato(self):
        for offset in (50,-50):
            with self.subTest(offset=offset):
                x=fixture(offset)
                y,r=render_observed_note(x,4800,43200,220,editable=(4800,43200),protected=((0,4800),(43200,48000)),generated_dev=True)
                self.assertEqual(r["state"],"RENDERED_GENERATED",r)
                before=measured_contour(x);after=measured_contour(y)
                print("automatic",offset,"center_before_after",before[0],after[0],"vibrato_before_after",before[1],after[1])
                self.assertLess(abs(after[0]),12)
                self.assertLess(abs(after[1]-before[1]),10)
                self.assertEqual(x[:4800].tobytes(),y[:4800].tobytes())
                self.assertEqual(x[43200:].tobytes(),y[43200:].tobytes())
                self.assertEqual(x.shape,y.shape)
    def test_silence(self):
        o=observe_note(np.zeros(48000,dtype="<f4"),4800,43200)
        self.assertEqual(o["state"],"ABSTAIN")
    def test_harmonic_dominance(self):
        x=fixture(harmonic=.55)
        o=observe_note(x,4800,43200)
        self.assertEqual(o["state"],"ABSTAIN")
    def test_unvoiced_gap(self):
        x=fixture();x[23000:26000]=0
        o=observe_note(x,4800,43200)
        self.assertEqual(o["state"],"ABSTAIN")
    def test_protected_rollback(self):
        x=fixture()
        y,r=render_observed_note(x,4800,43200,220,editable=(4800,43200),protected=((20000,21000),),generated_dev=True)
        self.assertEqual(r["state"],"ABSTAIN")
        self.assertEqual(x.tobytes(),y.tobytes())
    def test_no_scope(self):
        x=fixture()
        y,r=render_observed_note(x,4800,43200,220,editable=(4800,43200))
        self.assertEqual(r["reason"],"GENERATED_SCOPE_REQUIRED")
        self.assertEqual(x.tobytes(),y.tobytes())
    def test_bad_support(self):
        self.assertEqual(observe_note(fixture(),0,43200)["state"],"ABSTAIN")

if __name__=="__main__":
    unittest.main()
