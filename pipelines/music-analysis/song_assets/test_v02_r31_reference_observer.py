import hashlib,unittest
import numpy as np
from v02_r31_reference_observer import measure,pinned_role,GROUP,SIZE
class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.x=np.ones(GROUP*2+9,dtype=np.float32)*.1
        self.t=[(k,500.) for k in range(0,len(self.x),256)]
        self.fake=lambda f,p:{'frames':len(f),'pitches':p}
    def test_full_grid(self):
        q=measure(self.x,self.t,assessor=self.fake);self.assertEqual(q['tail_samples'],9);self.assertEqual(len(q['groups']),2);self.assertEqual(q['groups'][1]['relative_start'],GROUP);self.assertEqual(q['groups'][0]['state'],'DESCRIPTIVE_CANDIDATE')
    def test_missing(self):
        q=measure(self.x,[(0,500.)],assessor=self.fake);self.assertTrue(all(r['diagnostic'] is None for r in q['groups']))
    def test_unvoiced(self):
        t=[(k,0.) for k,h in self.t];q=measure(self.x,t,assessor=self.fake);self.assertTrue(all(r['diagnostic'] is None for r in q['groups']))
    def test_invalid_clock(self):
        with self.assertRaises(ValueError):measure(self.x,[(1,500.),(1,600.)])
    def test_no_assessor_output(self):
        q=measure(self.x,self.t,assessor=lambda f,p:None);self.assertEqual(q['groups'][0]['state'],'UNKNOWN_PITCH_OR_SUPPORT')
    def test_exact_role(self):
        raw=np.zeros((8*44100,2),dtype='<f4').tobytes();h=hashlib.sha256(raw).hexdigest();self.assertEqual(pinned_role(raw,h).shape,(352800,2))
        with self.assertRaises(ValueError):pinned_role(raw[:-8],h)
        with self.assertRaises(ValueError):pinned_role(raw,'f'*64)
    def test_real_algorithm_import(self):
        x=np.sin(2*np.pi*500*np.arange(GROUP)/16000).astype(np.float32);q=measure(x,[(k,500.) for k in range(0,len(x),256)]);self.assertEqual(q['groups'][0]['diagnostic']['source_identity'],'NOT_ASSESSED')
