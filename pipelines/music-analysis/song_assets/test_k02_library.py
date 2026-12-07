import unittest
import sap
import k02_library as k
import k02_corpus_consume as c
class Library(unittest.TestCase):
    def setUp(self):
        self.a=dict(source_sha256="1"*64,build_id="2"*64,seal_sha256="3"*64)
        self.b=dict(source_sha256="4"*64,build_id="5"*64,seal_sha256="6"*64)
        self.edge=dict(from_member=self.a,to_member=self.b,kind="COVER_OF")
        self.raw=sap.canonical(dict(format="audio-kg-k02-work-edge/1",**self.edge))
        self.edge["receipt_sha256"]=sap.digest(self.raw)
    def test_explicit_edge(self):
        r=k.work_edges([self.a,self.b],[self.edge],read_receipt=lambda _:self.raw,authorize_edge=lambda e,r:e==self.edge and r==self.raw)
        self.assertEqual(r[0]["state"],"EXTERNALLY_BOUND_RELATION_CANDIDATE")
    def test_edge_revoked(self):
        with self.assertRaisesRegex(ValueError,"authority"):k.work_edges([self.a,self.b],[self.edge],read_receipt=lambda _:self.raw,authorize_edge=lambda *a:False)
    def test_edge_wrong_version(self):
        with self.assertRaisesRegex(ValueError,"members"):k.work_edges([dict(self.a,build_id="0"*64),self.b],[self.edge],read_receipt=lambda _:self.raw,authorize_edge=lambda *a:True)
    def test_edge_tamper(self):
        with self.assertRaisesRegex(ValueError,"authority"):k.work_edges([self.a,self.b],[self.edge],read_receipt=lambda _:b"wrong",authorize_edge=lambda *a:True)
    def test_proposal_not_work_edge(self):
        def v(a):
            return dict(anchor=a,artifact_sha256="7"*64,plans=[dict(pointer="/plans/0",value=dict(kind="COVER",target_language="my",execution_state="BLOCKED_UNQUALIFIED",record_id="plan",finding_record_ids=[]))])
        z=k.group_proposals([v(self.a),v(self.b)])
        self.assertEqual(z[0]["state"],"SHARED_PROPOSAL_CANDIDATE");self.assertEqual(z[0]["denominator"],2)
        self.assertEqual(k.work_edges([self.a,self.b],[],read_receipt=lambda _:None,authorize_edge=lambda *a:False),[])
    def test_coverage_geometry(self):
        def r(a,hi,n):
            return (dict(kind="pitch_window_coverage",state="MEASURED_SCOPE",interval=[0,hi],value=dict(windows=8,valid_windows=n,abstained_windows=8-n)),a,dict(sample_rate_hz=44100))
        self.assertEqual(len(k.coverage_comparisons([r(self.a,352800,0),r(self.b,352800,6)])),1)
        self.assertEqual(k.coverage_comparisons([r(self.a,352800,0),r(self.b,882000,6)]),[])
    def test_pointer_and_typed_scope(self):
        self.assertEqual(c.pointer({"a/b":{"~x":[7]}},"/a~1b/~0x/0"),7)
        with self.assertRaisesRegex(ValueError,"pointer index"):c.pointer([1],"/01")
        self.assertNotEqual(c.scope(("NOTE_LABEL_TRANSITION","vocals",1)),c.scope(("CHORD_LABEL_TRANSITION","mix","major-minor","C","G")))
if __name__=="__main__":unittest.main()
