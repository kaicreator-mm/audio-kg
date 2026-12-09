import unittest,numpy as np
from v02_r2_acoustic_runs import runs
class Runs(unittest.TestCase):
    def test_cross_boundary(self):
        x=np.array([[0,1],[1,0],[1,-1],[1,0],[1,1],[0,0]],dtype=np.float32)
        z=runs(x,2)
        self.assertEqual(z["per_channel_samples"],[4,3])
        self.assertEqual(z["per_channel_run_count"],[1,3])
        self.assertEqual(z["per_channel_max_consecutive"],[4,1])
        self.assertEqual(z["per_channel_runs_ge3"],[1,0])
    def test_entire_windows(self):
        z=runs(np.ones((7,1),dtype=np.float32),2)
        self.assertEqual(z["per_channel_run_count"],[1])
        self.assertEqual(z["per_channel_max_consecutive"],[7])
        self.assertEqual(z["per_channel_runs_ge3"],[1])
        self.assertEqual(z["windows"][-1]["end_frame"],7)
    def test_empty(self):
        z=runs(np.zeros((6,2),dtype=np.float32),2)
        self.assertEqual(z["per_channel_run_count"],[0,0])
        self.assertEqual(z["per_channel_max_consecutive"],[0,0])
    def test_nonfinite(self):
        with self.assertRaises(ValueError):runs(np.array([[float("nan")]]),1)
    def test_reference_random(self):
        rng=np.random.default_rng(12)
        for n in (1,7,101):
            for r in (1,3,8,100):
                x=rng.choice([-1.2,0.0,0.5,1.0],size=(n,2))
                z=runs(x,r)
                for k in range(2):
                    a=[];length=0
                    for v in x[:,k]:
                        if abs(v)>=1:length+=1
                        elif length:a.append(length);length=0
                    if length:a.append(length)
                    self.assertEqual(z["per_channel_samples"][k],sum(a))
                    self.assertEqual(z["per_channel_run_count"][k],len(a))
                    self.assertEqual(z["per_channel_max_consecutive"][k],max(a,default=0))
                    self.assertEqual(z["per_channel_runs_ge3"][k],sum(v>=3 for v in a))
