import unittest
from v02_r2_gap_bounds import bounds, aggregate, BUCKETS


def row(n, rc, rs, h, rate=44100):
    hc=h[1]+h[3]+h[4]; hs=h[2]+h[3]+h[4]
    def p(v): return dict(zip(BUCKETS, [x*2*rate for x in v]))
    return dict(ordinal=n,rate=rate,coverage=dict(raw_cqt=rc/10,raw_stft=rs/10,hpss_cqt=hc/10,hpss_stft=hs/10),comparison_native_frames={'raw_cqt__hpss_cqt':p([10-hc,0,hc-rc,rc,0]),'raw_stft__hpss_stft':p([10-hs,0,hs-rs,rs,0]),'hpss_cqt__hpss_stft':p(h)})


class Tests(unittest.TestCase):
    def test_d25(self):
        self.assertEqual(bounds(row(25,0,2,[3,2,5,0,0]))['gap_fill_seconds'],[10,10])
    def test_d26(self):
        self.assertEqual(bounds(row(26,6,4,[4,2,0,4,0],48000))['common_gap_seconds'],[8,8])
        self.assertEqual(bounds(row(26,6,4,[4,2,0,4,0],48000))['gap_fill_seconds'],[0,0])
    def test_d29(self):
        x=bounds(row(29,8,6,[0,2,1,6,1]));self.assertEqual(x['gap_fill_seconds'],[0,4]);self.assertEqual(x['raw_conflict_seconds'],[0,2])
    def test_all_abstain_and_agree(self):
        self.assertEqual(bounds(row(21,0,0,[10,0,0,0,0]))['gap_fill_seconds'],[0,0])
        self.assertEqual(bounds(row(37,10,10,[0,0,0,10,0]))['common_gap_seconds'],[0,0])
    def test_aggregate(self):
        x=aggregate([row(21,0,0,[10,0,0,0,0]),row(25,0,2,[3,2,5,0,0]),row(34,0,0,[7,3,0,0,0]),row(26,6,4,[4,2,0,4,0],48000),row(29,8,6,[0,2,1,6,1]),row(37,10,10,[0,0,0,10,0])]);self.assertEqual(x['bounds']['gap_fill_seconds'],[16,20]);self.assertEqual(x['total_seconds'],120)
    def test_reject(self):
        x=row(21,0,0,[10,0,0,0,0]);x['coverage']['raw_cqt']=.5
        with self.assertRaises(ValueError):bounds(x)
        x=row(21,0,0,[10,0,0,0,0]);x['comparison_native_frames']['raw_cqt__hpss_cqt']['both_abstain']-=1
        with self.assertRaises(ValueError):bounds(x)
        x=row(21,0,0,[10,0,0,0,0]);x['comparison_native_frames']['raw_cqt__hpss_cqt'].update(both_abstain=0,left_only=882000)
        with self.assertRaises(ValueError):bounds(x)
        x=row(21,0,0,[10,0,0,0,0])
        with self.assertRaises(ValueError):aggregate([x,x])

if __name__=='__main__':unittest.main()
