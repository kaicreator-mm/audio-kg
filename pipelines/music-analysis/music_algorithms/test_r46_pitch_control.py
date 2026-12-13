import unittest
import numpy as np
from .r46_pitch_control import plan_note, render_note

class PitchControlTest(unittest.TestCase):
    def fixture(self, offset=50):
        n=48000
        t=np.arange(n)/48000
        hz=220*2**((offset+20*np.sin(2*np.pi*5*t))/1200)
        phase=np.cumsum(hz)/48000
        x=(.4*np.cos(2*np.pi*phase)+.08*np.cos(4*np.pi*phase)).astype("<f4")
        m=np.flatnonzero(np.diff(np.floor(phase))>0)+1
        m=m[(m>5000)&(m<43000)]
        idx=np.arange(0,n,240)
        p=np.column_stack([idx,hz[idx]])
        c=np.full(len(p),.95)
        return x,m,p,c
    def call(self, x,m,p,c, **kw):
        args=dict(editable=(4800,43200),protected=((0,4800),(43200,48000)),independent_agreement=True,generated_dev=True)
        args.update(kw)
        return render_note(x,m,p,c,220,**args)
    def test_plan_residual(self):
        x,m,p,c=self.fixture()
        a=plan_note(p[:,1],c,220,independent_agreement=True)
        self.assertEqual(a["state"],"CANDIDATE")
        self.assertEqual(a["shift_cents"],-50)
        np.testing.assert_allclose(np.asarray(a["residual_cents"]),1200*np.log2(p[:,1]/220)-a["center_cents"])
    def test_both_directions(self):
        for offset in (50,-50):
            with self.subTest(offset=offset):
                x,m,p,c=self.fixture(offset)
                before=x.tobytes()
                y,a=self.call(x,m,p,c)
                self.assertEqual(a["state"],"RENDERED_GENERATED")
                self.assertEqual(len(x),len(y))
                self.assertEqual(x.tobytes(),before)
                self.assertEqual(x[:4800].tobytes(),y[:4800].tobytes())
                self.assertEqual(x[43200:].tobytes(),y[43200:].tobytes())
                # Independent spectral measurement on settled interior; no F0 oracle as evaluator.
                def peak(z):
                    z=z[12000:36000]
                    spec=np.abs(np.fft.rfft(z*np.hanning(len(z)),n=262144))
                    k=np.argmax(spec[900:1400])+900
                    return k*48000/262144
                delta=1200*np.log2(peak(y)/peak(x))
                self.assertLess(abs(delta+offset),15)
                print("offset",offset,"spectral_delta_cents",round(delta,3))
    def test_wrong_marks(self):
        x,m,p,c=self.fixture()
        y,a=self.call(x,m[::2],p,c)
        self.assertEqual(a["state"],"ABSTAIN")
        self.assertEqual(y.tobytes(),x.tobytes())
    def test_protection(self):
        x,m,p,c=self.fixture()
        y,a=self.call(x,m,p,c,protected=((15000,16000),))
        self.assertEqual(a["reason"],"PROTECTION_OVERLAP")
        self.assertEqual(y.tobytes(),x.tobytes())
    def test_no_authority(self):
        x,m,p,c=self.fixture()
        y,a=self.call(x,m,p,c,generated_dev=False)
        self.assertEqual(a["reason"],"GENERATED_SCOPE_REQUIRED")
        self.assertEqual(y.tobytes(),x.tobytes())
    def test_low_confidence(self):
        x,m,p,c=self.fixture()
        c[3]=.5
        y,a=self.call(x,m,p,c)
        self.assertEqual(a["reason"],"UNQUALIFIED_OBSERVATION")
    def test_missing_agreement(self):
        x,m,p,c=self.fixture()
        y,a=self.call(x,m,p,c,independent_agreement=False)
        self.assertEqual(a["reason"],"INDEPENDENT_AGREEMENT_REQUIRED")
    def test_unqualified_offset(self):
        x,m,p,c=self.fixture(25)
        y,a=self.call(x,m,p,c)
        self.assertEqual(a["reason"],"NO_QUALIFIED_SHIFT")
        self.assertEqual(y.tobytes(),x.tobytes())
    def test_no_change(self):
        x,m,p,c=self.fixture(0)
        y,a=self.call(x,m,p,c)
        self.assertEqual(a["state"],"NO_CHANGE")
        self.assertEqual(y.tobytes(),x.tobytes())
    def test_octave_conflict(self):
        x,m,p,c=self.fixture()
        p[50:70,1]*=2
        a=plan_note(p[:,1],c,220,independent_agreement=True)
        self.assertEqual(a["state"],"ABSTAIN")

if __name__=="__main__":
    unittest.main()
