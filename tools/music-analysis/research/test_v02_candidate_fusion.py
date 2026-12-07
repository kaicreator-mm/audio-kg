import unittest
from v02_candidate_fusion import fuse, project_two_route_buckets


def r(a,b,v):
    return dict(start_frame=a,end_frame=b,label=v)


class FusionTests(unittest.TestCase):
    def test_overlap_and_conflict(self):
        z=fuse({'raw_cqt':[r(0,4,[0,'maj']),r(4,10,None)],
                'raw_stft':[r(0,2,[0,'maj']),r(2,5,[1,'min']),r(5,10,None)]},0,10)
        self.assertEqual(z['state_frames'],dict(CROSS_FAMILY_AGREEMENT=2,CONFLICT=2,SINGLE_FAMILY_CANDIDATE=1,ABSTAIN=5))
        self.assertEqual(z['candidate_frames'],3)
        self.assertIsNone(z['rows'][1]['label'])

    def test_correlated_votes(self):
        z=fuse({'raw_cqt':[r(0,10,[0,'maj'])],'hpss_cqt':[r(0,10,[0,'maj'])],
                'raw_stft':[r(0,10,None)]},0,10)
        self.assertEqual(z['state_frames'],{'SINGLE_FAMILY_CANDIDATE':10})

    def test_intra_family_conflict(self):
        z=fuse({'raw_cqt':[r(0,10,[0,'maj'])],'hpss_cqt':[r(0,10,[1,'maj'])],
                'raw_stft':[r(0,10,[0,'maj'])]},0,10)
        self.assertEqual(z['state_frames'],{'CONFLICT':10})
        self.assertTrue(z['rows'][0]['intra_family_conflict'])

    def test_hpss_fill(self):
        z=fuse({'raw_cqt':[r(0,10,None)],'hpss_cqt':[r(0,10,[0,'maj'])],
                'raw_stft':[r(0,10,[0,'maj'])]},0,10)
        self.assertEqual(z['state_frames'],{'CROSS_FAMILY_AGREEMENT':10})

    def test_reject_invalid(self):
        for bad in ([r(1,10,None)],[r(0,9,None)],[r(0,10,[12,'maj'])]):
            with self.assertRaises(ValueError):fuse({'raw_cqt':bad,'raw_stft':[r(0,10,None)]},0,10)
        with self.assertRaises(ValueError):fuse({'raw_cqt':[r(0,10,None)],'raw_stft':[r(0,10,None)],'adaptive_cqt':[r(0,10,None)]},0,10)

    def test_b2_aggregate(self):
        z=project_two_route_buckets(dict(both_abstain=156,left_only=42,right_only=64,both_agree=128,both_conflict=10))
        self.assertEqual(z['candidate_fraction'],.585)
        self.assertEqual(z['agreement_only_fraction'],.32)
        self.assertEqual(z['state_duration']['CONFLICT'],10)

    def test_bad_buckets(self):
        with self.assertRaises(ValueError):project_two_route_buckets(dict(both_abstain=10))
        with self.assertRaises(ValueError):project_two_route_buckets(dict(both_abstain=0,left_only=0,right_only=0,both_agree=0,both_conflict=0))

if __name__=='__main__':unittest.main()
