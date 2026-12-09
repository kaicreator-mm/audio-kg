import unittest
import numpy as np
from .vocal_articulation_trajectory import describe,order,RATE
from .evaluate_vocal_r3_articulation import controls,evaluate
class ArticulationTests(unittest.TestCase):
    def setUp(self):
        t=np.arange(RATE)/RATE;self.x=np.sin(2*np.pi*220*t)+.4*np.sin(2*np.pi*660*t);self.p=np.full(RATE,220.)
    def test_silence(self):self.assertIsNone(describe(np.zeros(RATE))["median_change_db"])
    def test_invalid(self):
        with self.assertRaises(ValueError):describe(np.zeros(10))
        with self.assertRaises(ValueError):controls(self.x,self.p*0)
    def test_gain(self):
        a,b=describe(self.x),describe(self.x*.1)
        self.assertAlmostEqual(a["median_change_db"],b["median_change_db"],places=8)
    def test_controls_energy(self):
        for y in controls(self.x,self.p).values():self.assertAlmostEqual(np.linalg.norm(y),np.linalg.norm(self.x),places=8)
    def test_equal(self):self.assertEqual(order(describe(self.x),describe(self.x)),"ABSTAIN")
    def test_moving(self):
        t=np.arange(RATE)/RATE;moving=np.sin(2*np.pi*220*t)+(.5+.45*np.sin(2*np.pi*3*t))*np.sin(2*np.pi*1760*t)
        self.assertGreater(describe(moving)["median_change_db"],describe(self.x)["median_change_db"])
    def test_swaps(self):self.assertEqual(len(evaluate(self.x,self.p)),8)
