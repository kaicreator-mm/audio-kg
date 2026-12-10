import itertools
import math
import unittest
import numpy as np
from .vocal_pitch_hypotheses import decode
from .vocal_duration_alignment import align

class PitchTests(unittest.TestCase):
    def test_exact_kbest(self):
        frames=[[(220.,0.),(440.,.5),(None,1.)],[(220.,1.),(440.,0.),(None,2.)],[(220.,0.),(None,1.)]]
        def cost(path):
            total=sum(dict(f)[v] for f,v in zip(frames,path))
            for a,b in zip(path,path[1:]):
                total+=0 if a is None and b is None else 1 if a is None or b is None else .004*abs(1200*math.log2(a/b))
            return total
        allpaths=list(itertools.product(*(dict(f) for f in frames)))
        r=decode(frames,5)
        np.testing.assert_allclose([h["cost"] for h in r["hypotheses"]],sorted(map(cost,allpaths))[:5])
    def test_octave_distractor(self):
        r=decode([[(220,0),(440,2)],[(220,1),(440,0)],[(220,0),(440,2)]])
        self.assertEqual(r["hypotheses"][0]["pitch_hz"],[220,220,220])
    def test_gap(self):
        r=decode([[(220,0)],[(None,0)],[(440,0)]])
        self.assertEqual(r["hypotheses"][0]["pitch_hz"],[220,None,440])
    def test_true_jump(self):
        r=decode([[(220,0),(440,10)]]*3+[[(220,10),(440,0)]]*3)
        self.assertEqual(r["hypotheses"][0]["pitch_hz"],[220]*3+[440]*3)
    def test_tie(self):
        self.assertEqual(decode([[(220,0),(440,0)]])["cost_margin"],0)
    def test_invalid(self):
        for f in ([],[[]],[[(220,0),(220,1)]],[[(0,0)]],[[(220,-1)]]):
            with self.assertRaises(ValueError):decode(f)

class DurationTests(unittest.TestCase):
    def test_exact(self):
        e=np.ones((9,3))*4
        e[:2,0]=0;e[2:6,1]=0;e[6:,2]=0
        r=align(e,[(1,6)]*3)
        self.assertEqual([(q["start"],q["end"]) for q in r["segments"]],[(0,2),(2,6),(6,9)])
    def test_bruteforce(self):
        e=np.random.default_rng(381).uniform(size=(8,3));prior=[{2:.4},{3:.2},{}]
        r=align(e,[(1,5)]*3,prior)
        costs=[]
        for ds in itertools.product(range(1,6),repeat=3):
            if sum(ds)!=8:continue
            start=0;cost=0
            for j,d in enumerate(ds):
                cost+=e[start:start+d,j].sum()+prior[j].get(d,0);start+=d
            costs.append(cost)
        self.assertAlmostEqual(r["cost"],min(costs))
    def test_prior(self):
        r=align(np.zeros((6,2)),[(2,4)]*2,[{2:2,3:0,4:2},{2:2,3:0,4:2}])
        self.assertEqual(r["segments"][0]["end"],3)
    def test_impossible(self):
        self.assertIsNone(align(np.zeros((5,2)),[(3,4)]*2))
    def test_invalid(self):
        for e,b in (([[float("nan")]],[(1,1)]),([[0]],[(0,1)]),([[0]],[])):
            with self.assertRaises(ValueError):align(e,b)
