import copy,json,unittest
import r04_combination_witness as w
class Witness(unittest.TestCase):
    def setUp(self):
        self.policy=dict(actual_enhancement_qualified=False,production_qualified=False)
        self.z=dict(scope="CONSTRUCTED_ORACLE",baseline=True,supplement=True,gate="CONSISTENT_PULSE",oracle=True,shared=True,source_match=True,current_authority=True,budget="FIT",external_calls=0)
    def test_full_finite_domain(self):
        x=w.enumerate_witness(self.policy)
        self.assertEqual((x["checked"],x["allowed_count"],x["rejected_count"]),(1536,13,1523))
        self.assertEqual(x["production_allowed"],0)
    def test_exact_negative_constraints(self):
        for change,reason in [({"scope":"PRODUCTION"},"PRODUCTION_BLOCKED"),({"current_authority":False},"AUTHORITY"),({"source_match":False},"SOURCE_CLOCK"),({"external_calls":1},"EXTERNAL_CALL"),({"budget":"EXCEEDED"},"BUDGET"),({"baseline":False},"BASELINE_REQUIRED"),({"scope":"RETAINED_LOCAL"},"ORACLE_FORBIDDEN"),({"scope":"RETAINED_LOCAL","oracle":False},"ENHANCEMENT_UNQUALIFIED"),({"shared":False},"STATIC_FEATURE_REQUIRED"),({"oracle":False},"ORACLE_SCOPE_REQUIRED"),({"gate":"AMBIGUOUS"},"TRIGGER")]:
            self.assertEqual(w.check(dict(self.z,**change),self.policy),reason)
        self.assertEqual(w.check(self.z,self.policy),"ALLOWED_EVALUATION_ONLY")
    def test_policy_promotion_not_in_scope(self):
        with self.assertRaises(ValueError):w.enumerate_witness(dict(self.policy,production_qualified=True))
    def test_unknown_fields(self):
        with self.assertRaises(ValueError):w.check(dict(self.z,extra=True),self.policy)
if __name__=="__main__":unittest.main()
