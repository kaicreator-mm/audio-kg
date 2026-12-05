import unittest
import numpy as np
from music_algorithms.harmony import predict_chords
class Harmony(unittest.TestCase):
    def test_known_triads_and_abstention(self):
        x=np.zeros((12,6));x[[0,4,7],:2]=1;x[[9,0,4],2:4]=1
        self.assertEqual(predict_chords(x,[(0,200),(200,400),(400,600)],100),
                         [(0,200,(0,"maj")),(200,400,(9,"min")),(400,600,None)])
        with self.assertRaises(ValueError):predict_chords(x[:11],[(0,100)],100)
        with self.assertRaises(ValueError):predict_chords(x,[(100,0)],100)
        with self.assertRaises(ValueError):predict_chords(x,[(0,100)],0)
if __name__=="__main__":unittest.main()
