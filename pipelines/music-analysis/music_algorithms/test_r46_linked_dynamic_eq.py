import unittest
from unittest.mock import patch
import numpy as np
from .r46_section_contrast import sha,canon,clock
from .r46_linked_dynamic_eq import render_generated
class EqTests(unittest.TestCase):
    def setUp(self):
        self.t=np.arange(192000)/48000
        self.make(3000)
        self.c=dict(rate=48000,clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()),support=[48000,144000],protected=[[0,48000],[144000,192000]],transients=[[10000,10500]],role='GENERATED_EXPLICIT_MIX',intent='BAND_CONFLICT',center_hz=3000)
    def make(self,center,amp=.25):
        t=self.t;self.x=np.column_stack((.13*np.sin(2*np.pi*440*t)+amp*np.sin(2*np.pi*center*t),.11*np.sin(2*np.pi*440*t+.3)+.8*amp*np.sin(2*np.pi*center*t+.6))).astype('<f4')
    def bind(self):self.c.update(clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()))
    def call(self,**kw):
        args=dict(authorize=lambda *a:True,generated_dev=True);args.update(kw)
        return render_generated(self.x,self.c,sha(canon(self.c)),**args)
    def check(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertEqual(y[:48000].tobytes(),self.x[:48000].tobytes());self.assertEqual(y[144000:].tobytes(),self.x[144000:].tobytes())
        self.assertGreaterEqual(min(r['measurement']['target_cut_db']),.3)
        self.assertLessEqual(r['measurement']['channel_cut_difference_db'],.25)
        print('linked_eq',self.c['intent'],r)
    def test_conflict(self):self.check()
    def test_high_band(self):
        self.make(6500);self.bind();self.c.update(intent='HIGH_BAND_EXCESS',center_hz=6500);self.check()
    def test_low_energy(self):
        self.make(3000,.001);self.bind();y,r=self.call();self.assertEqual(r['reason'],'NO_BAND_EXCESS');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_unknown(self):
        self.c['intent']='SIBILANCE_INFERRED_FROM_MIX';self.assertEqual(self.call()[1]['reason'],'UNKNOWN_CONTEXT')
    def test_protected_transient(self):
        self.c['transients'].append([80000,81000]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_OR_TRANSIENT_SUPPORT')
    def test_missing_transient(self):
        self.c['transients']=[];self.assertEqual(self.call()[1]['reason'],'UNKNOWN_TRANSIENT_CONTEXT')
    def test_rate_clock(self):
        self.c['rate']=44100;self.assertEqual(self.call()[1]['reason'],'SAMPLE_RATE')
        self.c['rate']=48000;self.c['clock_id']='bad';self.assertEqual(self.call()[1]['reason'],'SOURCE_CLOCK')
    def test_authority(self):
        def fail(*a):raise RuntimeError('injected')
        y,r=self.call(authorize=fail);self.assertEqual(r['reason'],'AUTHORITY');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_backend_failure(self):
        with patch('music_algorithms.r46_linked_dynamic_eq._linked',side_effect=RuntimeError('injected')):
            y,r=self.call()
        self.assertEqual(r['reason'],'ROUTE_REFUSED');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_scope(self):self.assertEqual(self.call(generated_dev=False)[1]['reason'],'GENERATED_SCOPE')
if __name__=='__main__':unittest.main()
