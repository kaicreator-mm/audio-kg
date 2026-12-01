import json,pathlib,tempfile,unittest
from resident_benchmark import compare
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=pathlib.Path(self.t.name)
        self.a={'status':'DONE','arm':'isolated','plan_sha256':'a'*64,'runner_sha256':'b'*64,'tracks':[{'source_id':'0','measurement':'c'*64},{'source_id':'1','measurement':'d'*64}],'calls':[{},{}],'arm_wall_ns':100,'process_wall_ns':90}
        self.b=self.a|{'arm':'resident','calls':[{}],'arm_wall_ns':60,'process_wall_ns':50}
    def check(self):
        paths=[self.d/'a.json',self.d/'b.json']
        for p,v in zip(paths,[self.a,self.b]):p.write_text(json.dumps(v))
        return compare(paths)
    def test_pair(self):
        r=self.check();self.assertEqual(r['tracks'],2);self.assertEqual(r['ratio'],100/60)
    def test_drift(self):
        self.b['tracks']=[self.a['tracks'][0]|{'measurement':'z'*64},self.a['tracks'][1]]
        with self.assertRaises(ValueError):self.check()
    def test_wrong_runner(self):
        self.b['runner_sha256']='e'*64
        with self.assertRaises(ValueError):self.check()
    def test_failure(self):
        self.b['status']='HOLD_FAILED'
        with self.assertRaises(ValueError):self.check()
    def test_process_count(self):
        self.b['calls']=[{},{}]
        with self.assertRaises(ValueError):self.check()
if __name__=='__main__':unittest.main()
