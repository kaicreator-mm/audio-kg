import unittest
from beat_reference import compare
from tool_evidence import build
H=lambda c:c*64
class Test(unittest.TestCase):
    def test_beat_matching(self):
        x=compare([100,200,400],[150,390],1000,70)
        self.assertEqual((x['matched'],x['missed'],x['false_events']),(2,1,0))
        self.assertEqual(compare([],[],1000)['f1'],None)
        self.assertEqual(compare([],[100],1000)['false_events'],1)
    def test_beat_negative(self):
        for x in ([10,10],[-1],[1000],[True],[100,90]):
            with self.assertRaises(ValueError):compare(x,[],1000)
    def fixture(self):
        b={k:H('a') for k in ('content_sha','plan','context_identity','stage_identity','profile_sha256','runtime_sha256','tool_sha256')}
        r={'tool':'ffmpeg-loudnorm','stream':0,'start_ms':0,'end_ms':5000,'source_duration_ms':5000,'parameters':{'I':-23,'TP':-2,'LRA':7,'print_format':'json'}}
        p={'source_sha256':H('a'),'ffmpeg_sha256':H('a'),'status':'CANDIDATE_MEASUREMENT','integrated_lufs':-23.05,'true_peak_dbtp':-20.,'loudness_range_lu':0.,'gate_threshold_lufs':-33.05,'acceptedClaims':0,'scope':'CANDIDATE_NOT_CALIBRATED'}
        return b,r,p
    def test_candidate(self):
        b,r,p=self.fixture();x=build(b,r,p)
        self.assertEqual(x['authority'],'NOT_ADMITTED');self.assertIsNone(x['proposition'])
        with self.assertRaises(ValueError):build(b,r,p|{'source_sha256':H('b')})
        with self.assertRaises(ValueError):build(b,r|{'end_ms':4000},p)
    def test_null_and_reject(self):
        b,r,p=self.fixture()
        self.assertEqual(build(b,r,p|{'status':'INTEGRATED_LEVEL_UNAVAILABLE','integrated_lufs':None})['acceptedClaims'],0)
        for v in ({'acceptedClaims':True},{'acceptedClaims':1},{'integrated_lufs':None},{'loudness_range_lu':-1},{'true_peak_dbtp':float('inf')}):
            with self.assertRaises(ValueError):build(b,r,p|v)
if __name__=='__main__':unittest.main()
