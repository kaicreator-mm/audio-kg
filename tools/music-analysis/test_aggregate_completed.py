"""Private actual-fixture regression; no private data checked in."""
import argparse,contextlib,copy,json,sqlite3,sys,pathlib,tempfile,types,unittest
from aggregate_completed import load_runtime,report
P=pathlib.Path
class Test(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        with contextlib.closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as s:s.backup(self.c)
        self.addCleanup(self.c.close)
    def summary(self,ids=None,plan=None,profile=None):
        return report(self.c,PROFILE if profile is None else profile,PLAN if plan is None else plan,IDS if ids is None else ids,2)
    def test_real_both(self):
        r=self.summary();self.assertEqual((r['unique_contents'],r['selected_sources'],r['descriptor_tracks'],r['chord_windows'],r['unknown_windows']),(2,2,EXPECTED['descriptor_tracks'],EXPECTED['chord_windows'],EXPECTED['unknown_windows']));self.assertIsNone(r['cluster_sizes']);self.assertEqual(r['acceptedClaims'],0)
        self.assertEqual(r,self.summary(IDS[::-1]))
    def test_duplicate_selection(self):
        with self.assertRaises(ValueError):self.summary([IDS[0],IDS[0]])
    def test_missing_source(self):
        with self.assertRaises(ValueError):self.summary([IDS[0],'0'*64])
    def test_wrong_plan(self):
        with self.assertRaises(ValueError):self.summary(plan='0'*64)
    def test_wrong_profile(self):
        p=copy.deepcopy(PROFILE);p['id']='different'
        with self.assertRaises(ValueError):self.summary(profile=p)
    def test_partial_completion(self):
        self.c.execute('delete from completion where source_id=?',(IDS[0],))
        with self.assertRaises(ValueError):self.summary()
    def test_wrong_context(self):
        self.c.execute("update completion_binding set context_identity=? where source_id=?",('0'*64,IDS[0]))
        with self.assertRaises(ValueError):self.summary()
    def test_modified_stage(self):
        self.c.execute("update stage set payload='{}' where name='harmony_structure'")
        with self.assertRaises(ValueError):self.summary()
    def test_removed_origin(self):
        self.c.execute("delete from stage_origin where name='harmony_structure'")
        with self.assertRaises(ValueError):self.summary()
    def test_duplicate_content(self):
        from knowledge_consumption import integrity
        h,ci=self.c.execute('select content_sha,context_identity from completion_binding where source_id=?',(IDS[0],)).fetchone()
        sid='1'*64;integrity.bind_source(self.c,sid,h)
        self.c.execute('insert into completion values(?,?,?)',(sid,PLAN,h));self.c.execute('insert into completion_binding values(?,?,?,?)',(sid,PLAN,h,ci))
        r=self.summary(IDS+[sid]);self.assertEqual((r['selected_sources'],r['unique_contents'],r['chord_windows']),(3,2,EXPECTED['chord_windows']))
    def test_single(self):
        r=self.summary([IDS[0]]);self.assertEqual(r['unique_contents'],1);self.assertIsNone(r['cluster_sizes'])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--runtime',required=True);a.add_argument('--db',required=True);a.add_argument('--profile',required=True);a.add_argument('--plan',required=True);a.add_argument('--sources',required=True);a.add_argument('--expected',required=True);x=a.parse_args()
    load_runtime(x.runtime)
    import language_profile
    DB=P(x.db).resolve();PROFILE=language_profile.load(x.profile);PLAN=x.plan;IDS=json.loads(P(x.sources).read_text())
    EXPECTED=json.loads(P(x.expected).read_text())
    unittest.main(argv=[sys.argv[0],'-v'])
