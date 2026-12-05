import unittest
import numpy as np
from music_algorithms.periodicity import candidates
from music_algorithms.features import observe
from music_algorithms.structure import boundary_candidates

class FeaturesStructure(unittest.TestCase):
    def test_waveform_observations(self):
        r=22050
        x=np.zeros(4*r,dtype=np.float32)
        c,b,h=observe(x,r)
        self.assertEqual(c.shape,(12,1+len(x)//512))
        self.assertEqual((b,h),([],512))
        self.assertEqual(candidates(x[:,None],r),[])
        t=np.arange(len(x))/r
        x=(.1*np.sin(2*np.pi*261.6256*t)+.08*np.sin(2*np.pi*329.6276*t)+.06*np.sin(2*np.pi*391.9954*t)).astype(np.float32)
        c,b,h=observe(x,r)
        self.assertTrue(np.isfinite(c).all())
        self.assertEqual(c.shape[0],12)
        self.assertTrue(all(0<=v<len(x) for v in b))
        self.assertTrue({0,4,7}<=set(np.argsort(c.mean(axis=1))[-4:]))
        with self.assertRaisesRegex(ValueError,"recipe"):observe(x,16000)
    def test_structure_candidates(self):
        r=16000
        def changes(k):return [dict(track=t,delta_db=k,direction="RISE") for t in ("vocals","bass")]
        rows=boundary_candidates({2*r:changes(6),3*r:changes(12),8*r:changes(7),12*r:[dict(track="vocals",delta_db=15,direction="RISE")]},r)
        self.assertEqual([v["boundary_frame"] for v in rows],[3*r,8*r])
        self.assertTrue(all(v["state"]=="MULTITRACK_ENERGY_CHANGE_NOT_SECTION_TRUTH" for v in rows))
        self.assertEqual(boundary_candidates({},r),[])
if __name__=="__main__":unittest.main()
