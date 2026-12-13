import unittest
import numpy as np
from .r46_mix_headroom import digest,propose,render_generated


def fixture(rate=44100,amp=1.1):
    t=np.arange(rate)/rate
    z=amp*np.sin(2*np.pi*997*t)
    return np.column_stack((z,.61*z)).astype('<f4')


class HeadroomTest(unittest.TestCase):
    def args(self,x,rate=44100,**kw):
        d=dict(rate=rate,clock_id='native',expected_pcm_sha256=digest(x));d.update(kw);return d
    def test_generated_native(self):
        for rate in (44100,48000):
            x=fixture(rate);y,r=render_generated(x,**self.args(x,rate),authorize=lambda q:True,generated_dev=True)
            self.assertEqual(r['state'],'RENDERED_GENERATED',r)
            self.assertLessEqual(r['output_measurement']['conservative_peak_db'],-1.)
            self.assertEqual(y.shape,x.shape)
            g=10**(r['proposal']['gain_db']/20)
            self.assertLess(np.max(np.abs(y.astype(float)-x.astype(float)*g)),6e-8)
            self.assertFalse(r['execution_authority'])
            print('native',rate,r['proposal']['gain_db'],r['output_measurement']['ebu_peak_dbtp'],r['output_measurement']['grid16_peak_db'])
    def test_inter_sample(self):
        t=np.arange(48000);z=np.cos(np.pi/2*t+np.pi/4)
        x=np.column_stack((z,.7*z)).astype('<f4');p=propose(x,**self.args(x,48000),read_only=True)
        self.assertEqual(p['state'],'PROPOSAL',p)
        self.assertLess(p['measurement']['sample_peak_dbfs'],-1.)
        self.assertGreater(p['measurement']['conservative_peak_db'],-.2)
    def test_protected(self):
        x=fixture();p=propose(x,**self.args(x),read_only=True,protected=((0,len(x)),))
        self.assertEqual(p['reason'],'PROTECTED_GLOBAL_GAIN');self.assertGreater(p['required_cut_db'],1.)
    def test_identity(self):
        x=fixture(amp=.2);y,p=render_generated(x,**self.args(x),authorize=lambda q:True,generated_dev=True)
        self.assertEqual(p['state'],'NO_CHANGE');self.assertEqual(y.tobytes(),x.tobytes())
    def test_silence(self):
        x=np.zeros((44100,2),dtype='<f4');p=propose(x,**self.args(x),read_only=True)
        self.assertEqual(p['state'],'NO_CHANGE',p)
    def test_budget(self):
        x=fixture(amp=1.8);p=propose(x,**self.args(x),read_only=True)
        self.assertEqual(p['reason'],'GAIN_BUDGET')
    def test_authority(self):
        x=fixture();y,p=render_generated(x,**self.args(x),authorize=lambda q:False,generated_dev=True)
        self.assertEqual(p['reason'],'AUTHORITY');self.assertEqual(y.tobytes(),x.tobytes())
    def test_scope_and_binding(self):
        x=fixture();self.assertEqual(propose(x,**self.args(x))['reason'],'READ_ONLY_REQUIRED')
        self.assertEqual(propose(x,**self.args(x,expected_pcm_sha256='bad'),read_only=True)['reason'],'SOURCE_OR_CLOCK')
        self.assertEqual(render_generated(x,**self.args(x),authorize=lambda q:True)[1]['reason'],'GENERATED_SCOPE_REQUIRED')
if __name__=='__main__':unittest.main()
