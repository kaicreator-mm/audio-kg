import unittest
import numpy as np
from .r46_section_contrast import sha,canon,clock,propose,render_generated

class ContrastTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(192000)/48000
        self.x=np.column_stack((.16*np.sin(2*np.pi*220*t),.12*np.sin(2*np.pi*220*t+.4))).astype('<f4')
        self.c=dict(rate=48000,clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()),baseline=[0,48000],target=[96000,144000],contrast_delta_db=1.25,protected=[[0,96000],[144000,192000]],role='GENERATED_EXPLICIT_SECTIONS',section_evidence='CALLER_EXPLICIT')
    def call(self,**kw):
        q=dict(authorize=lambda *a:True,generated_dev=True);q.update(kw)
        return render_generated(self.x,self.c,sha(canon(self.c)),**q)
    def test_actual(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertAlmostEqual(r['contrast_after_db']-r['contrast_before_db'],1.25,places=5)
        self.assertLessEqual(r['inverse_gain_residual'],2e-7);self.assertEqual(y[:96000].tobytes(),self.x[:96000].tobytes());self.assertEqual(y[144000:].tobytes(),self.x[144000:].tobytes())
        print('actual',r)
    def test_cut(self):
        self.c['contrast_delta_db']=-1.5;y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertAlmostEqual(r['contrast_after_db']-r['contrast_before_db'],-1.5,places=5)
    def test_unknown(self):
        self.c['section_evidence']='REPETITION_ONLY';self.assertEqual(self.call()[1]['reason'],'UNKNOWN_SECTION_ROLE')
    def test_rate(self):
        self.c['rate']=44100;self.assertEqual(self.call()[1]['reason'],'SAMPLE_RATE')
    def test_protection(self):
        self.c['protected'].append([100000,110000]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_TARGET')
    def test_headroom(self):
        self.x[120000]=.88;self.c.update(clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()))
        y,r=self.call();self.assertEqual(r['reason'],'HEADROOM');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_authority(self):
        def fail(*a):raise RuntimeError('injected')
        y,r=self.call(authorize=fail);self.assertEqual(r['reason'],'AUTHORITY');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_binding(self):
        self.c['clock_id']='bad';self.assertEqual(self.call()[1]['reason'],'SOURCE_CLOCK')
    def test_neutral(self):
        self.c['contrast_delta_db']=0;y,r=self.call();self.assertEqual(r['state'],'NO_CHANGE');self.assertEqual(y.tobytes(),self.x.tobytes())
if __name__=='__main__':unittest.main()
