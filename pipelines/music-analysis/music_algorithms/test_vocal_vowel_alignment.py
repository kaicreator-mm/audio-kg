import unittest
import numpy as np
from .vocal_vowel_alignment import infer,evaluate_cells
class AlignmentTests(unittest.TestCase):
    def setUp(self):self.m=(np.zeros(1),np.ones(1),np.arange(5,dtype=float).reshape(-1,1))
    def test_exact(self):
        z=infer([[0.]]*4+[[1.]]*3,self.m,"ae",[(2,6)]*2)
        self.assertEqual(z["cells"],list("aaaaeee"));self.assertAlmostEqual(z["excess_cost_per_cell"],0)
    def test_wrong_order(self):
        x=[[0.]]*4+[[1.]]*3
        a=infer(x,self.m,"ae",[(2,6)]*2);b=infer(x,self.m,"ea",[(2,6)]*2)
        self.assertGreater(b["cost"],a["cost"])
    def test_infeasible(self):self.assertEqual(infer([[0.]]*3,self.m,"ae",[(2,3)]*2)["state"],"INFEASIBLE")
    def test_adjacent_repeat(self):
        with self.assertRaises(ValueError):infer([[0.]]*8,self.m,"aa",[(2,6)]*2)
    def test_nonadjacent_repeat(self):
        z=infer([[0.]]*3+[[1.]]*3+[[0.]]*3,self.m,"aea",[(2,5)]*3)
        self.assertEqual(z["cells"],list("aaaeeeaaa"))
    def test_missing_boundary(self):
        q=evaluate_cells(list("aaaeee"),"ae",list("aaaaaa"));self.assertIsNone(q["boundary_errors_cells"])
    def test_boundary(self):
        q=evaluate_cells(list("aaaeee"),"ae",list("aaaaee"));self.assertEqual(q["boundary_errors_cells"],[1])
    def test_bad_features(self):
        with self.assertRaises(ValueError):infer([[float("nan")]],self.m,"a",[(1,1)])
