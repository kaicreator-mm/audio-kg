import unittest
import numpy as np
from r43_duration_tail import reconcile, FADE


class TailTest(unittest.TestCase):
    def setUp(self):
        self.x = np.full(6000, .25, dtype='<f4')

    def test_trim_and_pad(self):
        for delta, state in ((120, 'COSINE_TRIM'), (-120, 'COSINE_PAD')):
            with self.subTest(delta=delta):
                raw = np.full(len(self.x)+delta, -.25, dtype='<f4')
                orig = raw.tobytes()
                y, r = reconcile(self.x, raw, tail_edit_allowed=True)
                k = min(len(raw),len(y))
                self.assertEqual(r['state'], state)
                self.assertEqual(len(y),len(self.x))
                self.assertEqual(y[:k-FADE].tobytes(), raw[:k-FADE].tobytes())
                self.assertEqual(y[k-FADE],raw[k-FADE])
                self.assertEqual(y[k-1:].tobytes(),np.zeros(len(y)-k+1,dtype='<f4').tobytes())
                self.assertEqual(raw.tobytes(),orig)
                self.assertTrue(np.all(np.diff(y[k-FADE:k]) >= 0))
                self.assertFalse(r['execution_authority'])

    def test_equal_and_protected(self):
        raw = -self.x
        y,r = reconcile(self.x,raw,tail_edit_allowed=False)
        self.assertEqual(r['state'],'EXACT')
        self.assertEqual(y.tobytes(),raw.tobytes())
        y,r = reconcile(self.x,raw[:-50],tail_edit_allowed=False)
        self.assertEqual(r['state'],'ABSTAIN_TAIL_PROTECTED')
        self.assertEqual(y.tobytes(),self.x.tobytes())

    def test_invalid_and_cap(self):
        for raw in (np.zeros(6961,dtype='<f4'), np.full(6000,np.nan,dtype='<f4'),np.full(6000,1.01,dtype='<f4')):
            y,r = reconcile(self.x,raw,tail_edit_allowed=True)
            self.assertTrue(r['state'].startswith('ABSTAIN_'))
            self.assertEqual(y.tobytes(),self.x.tobytes())
        with self.assertRaises(ValueError):
            reconcile(self.x,self.x,tail_edit_allowed=1)

    def test_boundaries(self):
        for d in (-960,960):
            raw=np.full(len(self.x)+d,.5,dtype='<f4')
            y,r=reconcile(self.x,raw,tail_edit_allowed=True)
            self.assertTrue(r['state'].startswith('COSINE_'))
            self.assertEqual(len(y),len(self.x))
            self.assertEqual(y[-1],0)

if __name__=='__main__': unittest.main()
