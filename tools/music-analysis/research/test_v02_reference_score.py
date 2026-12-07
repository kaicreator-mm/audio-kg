import unittest
from v02_reference_score import score, paired


def r(a,b,v): return dict(start_frame=a,end_frame=b,label=v)
A=[0,'maj']; B=[2,'min']


class Tests(unittest.TestCase):
    def test_overlap(self):
        self.assertEqual(score([r(0,6,A),r(6,10,B)], [r(0,4,A),r(4,8,B),r(8,10,None)], 0,10),
                         dict(correct=6,wrong=2,abstained=2,excluded=0))

    def test_no_chord_is_not_abstain(self):
        self.assertEqual(score([r(0,10,'N')],[r(0,3,'N'),r(3,7,None),r(7,10,A)],0,10),
                         dict(correct=3,wrong=3,abstained=4,excluded=0))

    def test_exclusion_is_reference_only(self):
        self.assertEqual(score([r(0,5,'UNASSESSABLE'),r(5,10,A)],[r(0,10,None)],0,10),
                         dict(correct=0,wrong=0,abstained=5,excluded=5))
        with self.assertRaises(ValueError): score([r(0,10,A)],[r(0,10,'UNASSESSABLE')],0,10)
        with self.assertRaises(ValueError): score([r(0,10,None)],[r(0,10,A)],0,10)

    def test_invalid_tiling(self):
        for bad in ([r(1,10,A)],[r(0,9,A)],[r(0,7,A),r(6,10,A)],[r(0,10,[12,'maj'])]):
            with self.assertRaises(ValueError): score([r(0,10,A)],bad,0,10)

    def item(self,h,rate):
        return dict(source=h,group=h,rate=rate,lo=0,hi=20*rate,
                    reference=[r(0,20*rate,A)],predictions={'base':[r(0,20*rate,None)],'candidate':[r(0,10*rate,A),r(10*rate,20*rate,B)]})

    def test_time_weighting(self):
        x=paired([self.item('a',22050),self.item('b',48000)])
        self.assertEqual(x['groups'],2)
        self.assertEqual(x['routes']['base']['accuracy_on_all_reference'],0)
        self.assertIsNone(x['routes']['base']['accuracy_on_labeled'])
        self.assertEqual(x['routes']['candidate']['correct_seconds'],20)
        self.assertEqual(x['routes']['candidate']['accuracy_on_all_reference'],.5)
        self.assertEqual(x['reference_authority'],'NOT_VERIFIED_BY_ARITHMETIC')

    def test_overlap_and_route_mismatch(self):
        a=self.item('a',1)
        with self.assertRaises(ValueError): paired([a,a])
        b=self.item('b',1);del b['predictions']['base']
        with self.assertRaises(ValueError): paired([a,b])

    def test_all_excluded(self):
        a=self.item('a',1);a['reference']=[r(0,20,'UNASSESSABLE')]
        self.assertIsNone(paired([a])['routes']['base']['accuracy_on_all_reference'])

if __name__ == '__main__': unittest.main()
