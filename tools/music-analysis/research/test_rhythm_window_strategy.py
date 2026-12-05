import unittest
from music_algorithms.rhythm import choose

class Routing(unittest.TestCase):
    def test_consistent_and_ambiguous(self):
        c=dict(sample_rate_hz=16000,frame_count=80000,source_channels=1)
        beats=list(range(0,80000,8000))
        stable=[dict(bpm=120,autocorrelation=.8)]
        out=choose(c,beats,stable)
        self.assertEqual(out["route"],"BEAT_SYNC_CQT")
        self.assertEqual(out["beat_truth"],"NOT_ASSESSED")
        self.assertEqual(out["windows"],[[a,b] for a,b in zip(beats,beats[1:]+[80000])])
        alt=stable+[dict(bpm=60,autocorrelation=.72)]
        out=choose(c,beats,alt)
        self.assertEqual(out["reason"],"HALF_DOUBLE_AMBIGUITY")
        self.assertEqual(out["route"],"FIXED_CQT_CANDIDATE")
        self.assertEqual(out["windows"],[[0,32000],[32000,64000],[64000,80000]])
        self.assertEqual(choose(c,beats,[dict(bpm=95,autocorrelation=.8)])["reason"],"GRID_PERIODICITY_CONFLICT")
        self.assertEqual(choose(c,beats,[dict(bpm=120,autocorrelation=.2)])["reason"],"INSUFFICIENT_PULSE")
        self.assertEqual(choose(c,[0,8000,16000,35000,43000,62000,70000],stable)["reason"],"IRREGULAR_GRID")
        self.assertEqual(choose(c,[],[])["route"],"FIXED_CQT_CANDIDATE")
    def test_reject_bad_geometry(self):
        c=dict(sample_rate_hz=16000,frame_count=80000,source_channels=1)
        for beats in ([0,80000],[8000,1000],[0,0]):
            with self.assertRaisesRegex(ValueError,"native beat frames"):choose(c,beats,[])
        with self.assertRaisesRegex(ValueError,"periodicity evidence"):
            choose(c,[],[dict(bpm=120,autocorrelation=float("nan"))])
if __name__=="__main__":unittest.main()
