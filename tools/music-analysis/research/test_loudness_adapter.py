import unittest,json
from loudness_adapter import parse
class Test(unittest.TestCase):
    def fixture(self,**kw):
        return json.dumps(dict(input_i='-23.05',input_tp='-20',input_lra='0',input_thresh='-33.05')|kw)
    def test_finite(self):
        self.assertEqual(parse(self.fixture())['integrated_lufs'],-23.05)
    def test_silence(self):
        r=parse(self.fixture(input_i='-inf',input_tp='-inf',input_thresh='-inf'))
        self.assertEqual(r['status'],'INTEGRATED_LEVEL_UNAVAILABLE');self.assertIsNone(r['integrated_lufs'])
    def test_reject(self):
        for x in ('',self.fixture()+self.fixture(),self.fixture(input_i='nan'),self.fixture(input_lra='-2')):
            with self.assertRaises(ValueError):parse(x)
if __name__=='__main__':unittest.main()
