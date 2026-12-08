import unittest
from v02_cost_policy import plan, compare, raw_gap_bounds

def r(a,b,v):return dict(start_frame=a,end_frame=b,label=v)
A=[0,'maj']; B=[1,'min']
class Tests(unittest.TestCase):
    def setUp(self):
        self.routes=dict(raw_cqt=[r(0,4,A),r(4,10,None)],raw_stft=[r(0,4,A),r(4,10,None)],hpss_cqt=[r(0,4,B),r(4,10,A)],hpss_stft=[r(0,4,A),r(4,10,A)])
    def test_gap_fill(self):
        z=compare(self.routes,0,10,selected=True)
        self.assertEqual((z['raw_candidate_frames'],z['full_candidate_frames'],z['guarded_candidate_frames']),(4,6,10))
        self.assertEqual(z['supplemental_contradiction_frames'],4)
        self.assertEqual(z['rows'][0]['label'],A)
    def test_unselected(self):
        z=compare(self.routes,0,10,selected=False)
        self.assertEqual(z['guarded_frames'],z['raw_frames'])
        self.assertEqual(z['supplemental_contradiction_frames'],0)
    def test_conflict_preserved(self):
        self.routes['raw_stft']=[r(0,4,B),r(4,10,None)]
        self.assertEqual(compare(self.routes,0,10,selected=True)['guarded_frames']['CONFLICT'],4)
    def test_plan(self):
        rows=[dict(key=[42,0],total_frames=20,abstain_frames=10),dict(key=[41,0],total_frames=40,abstain_frames=20),dict(key=[43,0],total_frames=20,abstain_frames=0),dict(key=[44,0],total_frames=20,abstain_frames=15)]
        self.assertEqual(plan(rows,2)['selected'],[(44,0),(41,0)])
        self.assertEqual(plan(rows,0)['calls'],0)
    def test_bad_plan(self):
        row=dict(key=[41,0],total_frames=20,abstain_frames=10)
        with self.assertRaises(ValueError):plan([row,row],1)
        with self.assertRaises(ValueError):plan([dict(row,abstain_frames=21)],1)
        with self.assertRaises(ValueError):plan([row],-1)
    def test_marginal_bounds(self):
        self.assertEqual(raw_gap_bounds(0,0),(1.,1.))
        self.assertEqual(raw_gap_bounds(1,1),(0.,0.))
        self.assertEqual(raw_gap_bounds(.5,.5),(0.,.5))
    def test_invalid_routes(self):
        with self.assertRaises(ValueError):compare({},0,10,selected=True)
if __name__=='__main__':unittest.main()
