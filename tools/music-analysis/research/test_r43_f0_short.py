import unittest
import numpy as np
from r43_f0_short import expected_ticks, measure, score


class ShortF0(unittest.TestCase):
    def test_short_actual(self):
        t=np.arange(48000)/48000
        x=(.08*np.sin(2*np.pi*220*t)+.3*np.sin(2*np.pi*440*t)+.12*np.sin(2*np.pi*660*t)).astype('<f4')
        x[24000:]=0
        supports=((0,6144),(9600,19200),(24000,33600))
        m=measure(x,supports)
        truth={k:220 if k<24000 else 0 for k in m['rows']}
        s=score(len(x),supports,truth,m['rows'])
        print('SHORT_CONTROL',s,flush=True)
        self.assertEqual(s['expected_frames'],7)
        self.assertEqual(s['known_voiced'],4)
        self.assertEqual(s['known_unvoiced'],3)
        self.assertEqual(s['missed_voiced'],0)
        self.assertEqual(s['false_voiced'],0)
        self.assertLessEqual(s['complete_voiced_median_cents'],12)
    def test_clock(self):
        self.assertEqual(expected_ticks(48000,((3,6147),(9600,19200))), (3075,12672,14208,15744))
        for supports in (((0,6141),),((1,6147),),((0,9600),(9000,18000)),((0,48003),)):
            with self.assertRaises(ValueError):expected_ticks(48000,supports)
    def test_missing(self):
        supports=((0,9600),)
        ticks=expected_ticks(48000,supports)
        ref=dict.fromkeys(ticks,220); pred=ref.copy();pred[ticks[0]]=None
        s=score(48000,supports,ref,pred)
        self.assertEqual(s['known_voiced'],3)
        self.assertEqual(s['missed_voiced'],1)
        self.assertEqual(s['observed_median_cents'],0)
        self.assertIsNone(s['complete_voiced_median_cents'])
        del pred[ticks[0]]
        with self.assertRaises(ValueError):score(48000,supports,ref,pred)

if __name__=='__main__':unittest.main()
