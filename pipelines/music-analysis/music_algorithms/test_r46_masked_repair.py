import unittest
import numpy as np
from .r46_masked_repair import sha,canon,clock,rms,render_generated
class RepairTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(48000)/48000
        self.clean=(.16*np.sin(2*np.pi*375*t)+.06*np.cos(2*np.pi*750*t)).astype('<f4')
        self.x=self.clean.copy();self.x[24000:24024]+=.45
        self.c=dict(rate=48000,clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()),mask=[24000,24024],protected=[[0,24000],[24024,48000]],defect_evidence='KNOWN_INSERTED_SHORT_CLICK',role='GENERATED_EXPLICIT_MASK')
    def bind(self):self.c.update(clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()))
    def call(self,**kw):
        a=dict(authorize=lambda *r:True,generated_dev=True);a.update(kw)
        return render_generated(self.x,self.c,sha(canon(self.c)),**a)
    def test_actual(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        a,b=self.c['mask'];before=rms(self.x[a:b]-self.clean[a:b]);after=rms(y[a:b]-self.clean[a:b])
        linear=np.linspace(float(self.x[a-1]),float(self.x[b]),b-a+2)[1:-1]
        e0=rms(linear-self.clean[a:b])
        self.assertLess(after,.1*before);self.assertLess(after,.5*e0)
        self.assertEqual(y[:a].tobytes(),self.x[:a].tobytes());self.assertEqual(y[b:].tobytes(),self.x[b:].tobytes())
        print('repair',before,after,e0,r)
    def test_clean_misrepair(self):
        self.x=self.clean.copy();self.bind();y,r=self.call()
        self.assertEqual(r['reason'],'NO_LOCAL_DEFECT_WITNESS',r);self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_noise_context(self):
        self.x=np.random.default_rng(14).normal(0,.1,len(self.x)).astype('<f4');self.x[24000:24024]+=.45;self.bind()
        y,r=self.call();self.assertIn(r['reason'],('CONTEXT_UNPREDICTABLE','WITNESS_MISMATCH'));self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_unknown(self):
        self.c['defect_evidence']='MIX_TRANSIENT_ONLY';self.assertEqual(self.call()[1]['reason'],'UNKNOWN_DEFECT')
    def test_protection(self):
        self.c['protected'].append([24005,24006]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_MASK')
    def test_rate_clock(self):
        self.c['rate']=44100;self.assertEqual(self.call()[1]['reason'],'SAMPLE_RATE')
        self.c['rate']=48000;self.c['clock_id']='bad';self.assertEqual(self.call()[1]['reason'],'SOURCE_CLOCK')
    def test_mask(self):
        self.c['mask']=[24000,24065];self.assertEqual(self.call()[1]['reason'],'MASK_SUPPORT')
    def test_authority(self):
        def fail(*a):raise RuntimeError('injected')
        y,r=self.call(authorize=fail);self.assertEqual(r['reason'],'AUTHORITY');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_real_refusal(self):
        y,r=self.call(generated_dev=False);self.assertEqual(r['reason'],'GENERATED_SCOPE');self.assertEqual(y.tobytes(),self.x.tobytes())
if __name__=='__main__':unittest.main()
