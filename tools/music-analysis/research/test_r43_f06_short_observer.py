import hashlib
import unittest
import numpy as np
from r43_f06_short_observer import observe


def tone(n, midi):
    t=np.arange(n)/48000
    h=440*2**((midi-69)/12)
    return (.2*np.sin(2*np.pi*h*t)+.07*np.sin(4*np.pi*h*t+.3)+.04*np.sin(6*np.pi*h*t)).astype('<f4')


class Observer(unittest.TestCase):
    def test_stationary_and_off_grid(self):
        for n,m in [(6144,57),(12000,63.45),(24000,69),(6144,43),(6144,73)]:
            x=tone(n,m); r=observe(x,((0,n),))
            self.assertEqual(r['observed_spans'],1,(n,m,r))
            err=abs(r['centers'][0]-m)*100
            self.assertLess(err,2)
            self.assertEqual(r['input_sha256'],hashlib.sha256(x.tobytes()).hexdigest())
            print('NOTE',n,m,err)
    def test_abstentions(self):
        rng=np.random.default_rng(419)
        x=np.r_[np.zeros(6144,dtype='<f4'),rng.uniform(-.2,.2,6144).astype('<f4'),tone(6144,60),tone(6144,67)]
        r=observe(x,((0,6144),(6144,12288),(12288,24576)))
        self.assertEqual(r['centers'],(None,None,None))
        self.assertEqual(r['expected_spans'],3)
        self.assertEqual(len(r['rows']),3)
        self.assertEqual(r['actual_dev_pairs'],0)
        self.assertEqual(r['renderer'],'NOT_RUN')
    def test_geometry_and_fixed_ticks(self):
        x=tone(18000,63)
        r=observe(x,((0,6144),(8000,18000)))
        self.assertEqual([p['tick'] for p in r['rows'][0]['points']],[1536,2304,3072,3840,4608])
        self.assertEqual(r['expected_spans'],2)
        for s in ((),((0,6143),),((0,7000),(6999,18000)),((0,True),),((0,18001),)):
            with self.assertRaises(ValueError):observe(x,s)
        for y in (x.astype(float),np.full_like(x,np.nan),np.full_like(x,1.1)):
            with self.assertRaises(ValueError):observe(y,((0,6144),))

if __name__=='__main__':unittest.main()
