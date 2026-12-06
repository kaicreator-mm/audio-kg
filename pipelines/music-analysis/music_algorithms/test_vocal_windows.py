import unittest
import numpy as np
from music_algorithms.vocal_windows import observe
class VocalWindows(unittest.TestCase):
    def test_controls(self):
        r=16000;t=np.arange(r)/r
        x=(.1*np.sin(2*np.pi*220*t)+.03*np.sin(2*np.pi*440*t)).astype("<f4")
        a=np.concatenate((np.stack((x,x),axis=1),np.zeros((r,2),dtype="<f4"),np.stack((x,-x),axis=1)))
        rows,d,m=observe(a,r)
        self.assertEqual(m.tolist(),[True,False,False])
        self.assertLess(abs(1200*np.log2(rows[0]["f0"]/220)),50)
        self.assertEqual(d.shape,(3,24));self.assertTrue(np.all(d[1:]==0))
        self.assertTrue(all(z["f0"] is None for z in rows[1:]))
        with self.assertRaises(ValueError):observe(a[:-1],r)
if __name__=="__main__":unittest.main()
