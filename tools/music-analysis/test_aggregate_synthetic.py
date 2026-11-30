"""Reproducible public synthetic fixture; no private corpus or GPU."""
import argparse,contextlib,json,pathlib,sqlite3,sys,tempfile,types,unittest
from aggregate_completed import load_runtime,report
P=pathlib.Path
class Synthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import numpy as np,soundfile as sf,unified,language_profile
        from knowledge_consumption import runtime
        cls.t=tempfile.TemporaryDirectory();cls.root=P(cls.t.name)
        cls.dbpath=cls.root/'fixture.sqlite'
        cls.profile=language_profile.load(RUNTIME/'profiles/my.json')
        k=runtime.load()
        x=types.SimpleNamespace(root=cls.root,mode='cpu',date=None,profile=cls.profile,knowledge=k,asr=[],gpu_root=None,omni_root=None)
        cfg=unified.plan_config(x);cls.plan=unified.identity('plan',cfg);cls.ids=[str(i)*64 for i in range(1,5)]
        t=np.arange(22050*3)/22050
        with contextlib.closing(unified.open_db(cls.dbpath)) as db:
            for i,notes in enumerate([(261.626,329.628,391.995),(293.665,349.228,440.),(329.628,415.305,493.883),()]):
                src=cls.root/f'tone{i}.wav';signal=sum((.12*np.sin(2*np.pi*f*t) for f in notes),np.zeros_like(t));sf.write(src,signal,22050)
                sid=cls.ids[i];h=unified.track(db,sid,src,cls.root,x,cfg)
                with db:
                    db.execute('insert into completion values(?,?,?)',(sid,cls.plan,h))
                    db.execute('insert into completion_binding values(?,?,?,?)',(sid,cls.plan,h,x.last_context_identity))
    @classmethod
    def tearDownClass(cls):cls.t.cleanup()
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        with contextlib.closing(sqlite3.connect(self.dbpath.as_uri()+'?mode=ro',uri=True)) as s:s.backup(self.c)
        self.addCleanup(self.c.close)
    def test_cluster_and_silence(self):
        r=report(self.c,self.profile,self.plan,self.ids,2)
        self.assertEqual((r['unique_contents'],r['descriptor_tracks']),(4,3))
        self.assertEqual(sum(c['tracks'] for c in r['cluster_sizes']),3)
        self.assertEqual(r['acceptedClaims'],0)
        self.assertEqual(r,report(self.c,self.profile,self.plan,self.ids[::-1],2))
    def test_below_minimum(self):
        r=report(self.c,self.profile,self.plan,self.ids[:2],2)
        self.assertIsNone(r['cluster_sizes'])
    def test_reject_partial_and_modified(self):
        self.c.execute('delete from completion_binding where source_id=?',(self.ids[0],))
        with self.assertRaises(ValueError):report(self.c,self.profile,self.plan,self.ids,2)
    def test_cross_plan(self):
        with self.assertRaises(ValueError):report(self.c,self.profile,'0'*64,self.ids,2)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--runtime',required=True);x=a.parse_args()
    RUNTIME=P(x.runtime).resolve();load_runtime(RUNTIME)
    unittest.main(argv=[sys.argv[0],'-v'])
