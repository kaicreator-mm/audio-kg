import unittest,itertools
import numpy as np
from .vocal_multi_f0 import decode,candidate_states,from_activations,framewise,_step

class MultiF0Tests(unittest.TestCase):
    def test_exact_small(self):
        frames=[[(220,-2),(330,-1)],[(220,-1),(440,-2)],[(330,-2)]]
        def cost(p):
            return sum(dict(candidate_states(f))[s] for f,s in zip(frames,p))+sum(_step(a,b,.002,.7) for a,b in zip(p,p[1:]))
        expected=min(map(cost,itertools.product(*[[s for s,c in candidate_states(f)] for f in frames])))
        self.assertAlmostEqual(decode(frames,beam=32)["cost"],expected)
    def test_simultaneous(self):
        r=decode([[(220,-2),(330,-2)]]*4)
        self.assertEqual(r["sets_hz"],[[220.,330.]]*4)
    def test_gap(self):
        r=decode([[(220,-2)],[],[(440,-2)]])
        self.assertEqual(r["sets_hz"],[[220.],[],[440.]])
    def test_order(self):
        f=[[(220,-2),(330,-1)],[(230,-2),(320,-1)]]
        self.assertEqual(decode(f),decode([x[::-1] for x in f]))
    def test_birth_death(self):
        self.assertAlmostEqual(_step((220,),(440,),.002,.7),1.4)
    def test_floor(self):
        f=from_activations([[1.,.4],[0.,0.]],[220,330])
        self.assertEqual(framewise(f),[[220.,330.],[]])
    def test_invalid(self):
        for f in ([[(220,0),(220,1)]],[[(0,0)]],[[(220,float("nan"))]]):
            with self.assertRaises(ValueError):decode(f)
        with self.assertRaises(ValueError):from_activations([[-1]], [220])
