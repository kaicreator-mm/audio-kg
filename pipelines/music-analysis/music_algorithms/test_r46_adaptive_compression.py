import unittest
from unittest.mock import patch
import numpy as np
from .r46_section_contrast import sha,canon,clock
from .r46_adaptive_compression import compare_generated,compress
class CompressionTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(192000)/48000
        amp=np.full(len(t),.1);amp[60000:132000]=.56
        self.x=np.column_stack((amp*np.sin(2*np.pi*220*t),.7*amp*np.sin(2*np.pi*220*t+.3))).astype('<f4')
        self.c=dict(rate=48000,clock_id=clock(self.x,48000),source_sha256=sha(self.x.tobytes()),support=[48000,144000],protected=[[0,48000],[144000,192000]],transients=[[50000,51000]],target_cut_db=1.4,role='GENERATED_EXPLICIT_MIX',intent='LOCAL_DYNAMIC_CONTRAST')
    def call(self,**kw):
        a=dict(authorize=lambda *a:True,generated_dev=True);a.update(kw)
        return compare_generated(self.x,self.c,sha(canon(self.c)),**a)
    def test_actual(self):
        y,r=self.call();self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertEqual(len(r['attempts']),4);q=r['attempts'][r['selected_index']]
        self.assertLessEqual(abs(q['core_cut_db']-1.4),.5);self.assertLessEqual(q['transient_cut_db'],.5)
        self.assertEqual(y[:48000].tobytes(),self.x[:48000].tobytes());self.assertEqual(y[144000:].tobytes(),self.x[144000:].tobytes())
        print('compression',r['selected_index'],r['attempts'])
    def test_transient_guard(self):
        self.c['transients']=[[80000,81000]]
        y,r=self.call();self.assertEqual(r['reason'],'NO_ELIGIBLE_CANDIDATE',r);self.assertTrue(any(z.get('reason')=='TRANSIENT_GUARD' for z in r['attempts']));self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_unknown(self):
        self.c['transients']=[];self.assertEqual(self.call()[1]['reason'],'UNKNOWN_TRANSIENT_CONTEXT')
    def test_protection(self):
        self.c['protected'].append([80000,81000]);self.assertEqual(self.call()[1]['reason'],'PROTECTED_SUPPORT')
    def test_rate_clock(self):
        self.c['rate']=44100;self.assertEqual(self.call()[1]['reason'],'SAMPLE_RATE')
        self.c['rate']=48000;self.c['clock_id']='bad';self.assertEqual(self.call()[1]['reason'],'SOURCE_CLOCK')
    def test_authority(self):
        def fail(*a):raise RuntimeError('injected')
        y,r=self.call(authorize=fail);self.assertEqual(r['reason'],'AUTHORITY');self.assertEqual(y.tobytes(),self.x.tobytes())
    def test_scope(self):self.assertEqual(self.call(generated_dev=False)[1]['reason'],'GENERATED_SCOPE')
    def test_route_failure(self):
        def backend(x,**kw):
            if kw['settings'].threshold_db==-9 and kw['settings'].ratio==1.5:
                x[:]=0;raise RuntimeError('injected')
            return compress(x,**kw)
        with patch('music_algorithms.r46_adaptive_compression.compress',side_effect=backend):
            y,r=self.call()
        self.assertEqual(r['attempts'][0]['reason'],'ROUTE_EXCEPTION');self.assertEqual(len(r['attempts']),4)
        self.assertEqual(sha(self.x.tobytes()),self.c['source_sha256'])
    def test_target_bound(self):
        self.c['target_cut_db']=4;self.assertEqual(self.call()[1]['reason'],'TARGET_BOUND')
if __name__=='__main__':unittest.main()
