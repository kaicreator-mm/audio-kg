"""Pure boundary and recurrence contract regression, independent of E08 assets."""
import copy,json,unittest
import sap
from k02_structure_supplement import combine,readback

class Tests(unittest.TestCase):
    def setUp(self):
        self.anchor=dict(source_sha256="1"*64,build_id="2"*64,seal_sha256="3"*64)
        self.clock=dict(frame_count=1000,sample_rate_hz=10,source_channels=2)
        self.profile=dict(anchor=self.anchor,clock=self.clock,profile_sha256="4"*64,acceptedClaims=0,rights="UNKNOWN",roles={"sections":{"status":"NOT_RUN"}},missing_records=[{"kind":"missing_sections"}],dimensions={"structure":{"professional_state":"NO_RETAINED_FINDING"}})
        self.blocks=[dict(interval=[i*100,(i+1)*100],usable=True) for i in range(10)]
        self.bridge=dict(format="audio-kg-e08-role-evidence-bridge/1",acceptedClaims=0,anchor=self.anchor,clock=self.clock,profile_sha256="4"*64,ordinal=1,canonical_roles_unchanged=True,rights="UNKNOWN",structure=dict(section_truth="NOT_ASSESSED",canonical_sections="NOT_RUN",blocks=self.blocks,boundaries=[dict(frame=100,novelty=.5),dict(frame=110,novelty=.7)],repetition_pairs=[dict(a=[0,100],b=[200,300],similarity=.9)]))
        self.q=dict(format="audio-kg-e08-retained-structure-challenger/1",acceptedClaims=0,source_anchor=self.anchor,ordinal=1,boundary_truth="NOT_ASSESSED",repetition_truth="NOT_ASSESSED",blocks=10,baseline_boundaries=[100,110],energy_boundaries=[dict(boundary_frame=103,start_frame=80,end_frame=130,score=10.,state="MULTITRACK_ENERGY_CHANGE_NOT_SECTION_TRUTH")],matched_boundaries=[[100,103,3]],energy_diverse_pairs=[[1.,0,2],[2.,1,4]],baseline_diverse_overlap=1)
    def args(self):
        rb=sap.canonical(self.bridge);bh=sap.digest(rb)
        q=dict(self.q,bridge_sha256=bh);rq=sap.canonical(q);qh=sap.digest(rq)
        return self.profile,rb,bh,rq,qh
    def run_view(self):
        return combine(*self.args(),authorize_evidence=lambda *a:True)
    def test_match_singleton_and_dedup(self):
        v=self.run_view()
        self.assertEqual(v["counts"],dict(novelty_boundaries=2,energy_boundaries=1,agreements=1,singletons=1,novelty_pairs=1,energy_pairs=2,shared_pairs=1,union_pairs=2))
        self.assertEqual(v["recurrence_pairs"][0]["novelty_similarity"],.9)
        self.assertEqual(v["recurrence_pairs"][0]["energy_distance_db"],1.)
        self.assertEqual(v["score_semantics"]["cross_route_ranking"],"NOT_COMPARABLE")
        self.assertEqual(v["canonical_sections"],"NOT_RUN")
    def test_abstain(self):
        self.bridge["structure"]["boundaries"]=[];self.bridge["structure"]["repetition_pairs"]=[]
        self.q.update(baseline_boundaries=[],energy_boundaries=[],matched_boundaries=[],energy_diverse_pairs=[],baseline_diverse_overlap=0)
        v=self.run_view()
        self.assertEqual(v["boundary_route"],"ABSTAIN_NO_CANDIDATE")
        self.assertEqual(v["recurrence_route"],"ABSTAIN_NO_CANDIDATE")
    def test_nontransitive_match(self):
        self.q["matched_boundaries"].append([110,103,7])
        with self.assertRaises(ValueError):self.run_view()
    def test_duplicate_and_degree(self):
        self.q["energy_diverse_pairs"]=[[1.,0,2],[2.,0,2]]
        with self.assertRaises(ValueError):self.run_view()
        self.q["energy_diverse_pairs"]=[[1.,0,2],[2.,0,3],[3.,0,4]]
        with self.assertRaises(ValueError):self.run_view()
    def test_invalid_support(self):
        self.q["energy_diverse_pairs"]=[[1.,0,10]]
        with self.assertRaises(ValueError):self.run_view()
        self.q["energy_diverse_pairs"]=[[1.,0,1]]
        with self.assertRaises(ValueError):self.run_view()
    def test_wrong_source(self):
        self.q["source_anchor"]=dict(self.anchor,source_sha256="0"*64)
        with self.assertRaises(ValueError):self.run_view()
    def test_wrong_receipt_or_authority(self):
        p,rb,bh,rq,qh=self.args()
        for args in ((p,rb,"0"*64,rq,qh),(p,rb,bh,rq,"0"*64)):
            with self.assertRaises(ValueError):combine(*args,authorize_evidence=lambda *a:True)
        with self.assertRaises(ValueError):combine(p,rb,bh,rq,qh,authorize_evidence=lambda *a:False)
    def test_no_role_promotion(self):
        self.profile["roles"]["sections"]["status"]="AVAILABLE"
        with self.assertRaises(ValueError):self.run_view()
    def test_readback_drift(self):
        v=self.run_view();a=self.args()
        self.assertEqual(readback(*a,v,authorize_evidence=lambda *a:True),v)
        v=copy.deepcopy(v);v["counts"]["agreements"]=3
        with self.assertRaises(ValueError):readback(*a,v,authorize_evidence=lambda *a:True)
    def test_wrong_overlap(self):
        self.q["baseline_diverse_overlap"]=0
        with self.assertRaises(ValueError):self.run_view()
