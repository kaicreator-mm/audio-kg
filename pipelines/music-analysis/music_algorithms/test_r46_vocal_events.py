import unittest
import numpy as np
from .r46_vocal_events import treat_generated
from .vocal_production_l1 import sha, classify

def fixture(kind):
    t=np.arange(9600)/48000
    if kind=="sibilance":z=.16*np.sin(2*np.pi*7000*t)
    elif kind=="plosive":z=.5*np.exp(-((t-.1)/.007)**2)
    elif kind=="breath":
        rng=np.random.default_rng(47)
        f=np.fft.rfftfreq(len(t),1/48000)
        s=np.fft.rfft(rng.normal(size=len(t)))
        s[(f<2000)|(f>=9000)]=0
        z=np.fft.irfft(s,n=len(t));z=.065*z/np.std(z)
    elif kind=="ambiguous":
        rng=np.random.default_rng(47)
        f=np.fft.rfftfreq(len(t),1/48000)
        s=np.fft.rfft(rng.normal(size=len(t)));s[(f<2000)|(f>=9000)]=0
        s[(f>=5000)&(f<9000)]*=3
        z=np.fft.irfft(s,n=len(t));z=.07*z/np.std(z)
    else:z=.2*np.sin(2*np.pi*220*t)
    x=(.18*np.sin(2*np.pi*220*np.arange(28800)/48000)).astype("<f4")
    x[9600:19200]=z.astype("<f4");return x

class EventTests(unittest.TestCase):
    def call(self,x,kind,**kw):
        a=dict(event=dict(kind=kind,support=(9600,19200),annotation="EXPLICIT_GENERATED_EVENT"),
               protected=((0,9600),(19200,28800)),clock_id="native",expected_sha256=sha(x),
               authorize_event=lambda q:True,generated_dev=True)
        a.update(kw);return treat_generated(x,**a)
    def test_actual_events(self):
        for k in ("sibilance","plosive","breath"):
            with self.subTest(kind=k):
                x=fixture(k);y,r=self.call(x,k)
                self.assertEqual(r["state"],"RENDERED_GENERATED",r)
                self.assertGreater(r["band_reduction_db"],3)
                self.assertLessEqual(r["band_reduction_db"],6.5)
                self.assertEqual(x[:9600].tobytes(),y[:9600].tobytes())
                self.assertEqual(x[19200:].tobytes(),y[19200:].tobytes())
                self.assertEqual(x.shape,y.shape)
                self.assertFalse(r["execution_authority"])
                print("event",k,r["band_reduction_db"],"peak",r["oversampled_peak"])
    def test_fixture_classification(self):
        # Explicitly verify that the synthetic signals exercise the intended
        # C01 predicates, not just their nominal labels.
        b=fixture("breath")[9600:19200];a=fixture("ambiguous")[9600:19200]
        self.assertTrue(classify(b,"vocal.breath.control"))
        self.assertFalse(classify(b,"vocal.dynamics.deess"))
        self.assertTrue(classify(a,"vocal.breath.control"))
        self.assertTrue(classify(a,"vocal.dynamics.deess"))
    def test_ambiguous(self):
        x=fixture("ambiguous");y,r=self.call(x,"sibilance")
        self.assertEqual(r["reason"],"EVENT_CLASS_CONFLICT");self.assertEqual(x.tobytes(),y.tobytes())
    def test_wrong_class(self):
        x=fixture("voiced");self.assertEqual(self.call(x,"breath")[1]["reason"],"EVENT_CLASS_CONFLICT")
    def test_consonant(self):
        x=fixture("sibilance");y,r=self.call(x,"consonant")
        self.assertEqual(r["reason"],"PROTECTED_OR_UNKNOWN_CLASS");self.assertEqual(x.tobytes(),y.tobytes())
    def test_protection(self):
        x=fixture("sibilance");y,r=self.call(x,"sibilance",protected=((10000,11000),))
        self.assertEqual(r["reason"],"PROTECTED");self.assertEqual(x.tobytes(),y.tobytes())
    def test_unknown_annotation(self):
        x=fixture("breath");self.assertEqual(self.call(x,"breath",event=dict(kind="breath",support=(9600,19200),annotation="UNKNOWN"))[1]["reason"],"UNKNOWN_ANNOTATION")
    def test_scope_binding_authority(self):
        x=fixture("breath")
        self.assertEqual(self.call(x,"breath",generated_dev=False)[1]["reason"],"GENERATED_SCOPE_REQUIRED")
        self.assertEqual(self.call(x,"breath",expected_sha256="bad")[1]["reason"],"SOURCE_OR_CLOCK")
        self.assertEqual(self.call(x,"breath",authorize_event=lambda q:False)[1]["reason"],"AUTHORITY")
    def test_zero_strength(self):
        x=fixture("breath");y,r=self.call(x,"breath",gain_db=0)
        self.assertEqual(r["state"],"NO_CHANGE");self.assertEqual(x.tobytes(),y.tobytes())
if __name__=="__main__":unittest.main()
