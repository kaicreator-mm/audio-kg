import unittest
import v02_dev_wave as v
class TestDevWave(unittest.TestCase):
    def test_scope(self):
        p=dict(dev=list(range(60)),iteration_candidate=list(range(60,80)),locked_final_candidate=list(range(80,100)))
        self.assertEqual(v.select(p,[5,6,7,8],list(range(4))),list(range(4,8)))
        for ords,prior in [([1,2,3,4],[]),([5,6,7,8],[4]),([60,61,62,63],[])]:
            with self.assertRaises(ValueError):v.select(p,ords,prior)
        with self.assertRaises(ValueError):v.select(dict(p,locked_final_candidate=list(range(79,99))),[5,6,7,8],[])
if __name__=="__main__":unittest.main()
