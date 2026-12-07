"""P09 atomic aggregate attempts: no reset through another interval/child."""
import json
import unittest
import pipeline_v2_trial_budget as b
import sap_v2_contract as c
from test_pipeline_v2_trial_budget import TrialBudget
class Bounded(TrialBudget):
    def setUp(self):
        super().setUp()
        self.children += [self.child("mix_cpu","R02A","third"),self.child("prepare","R01","alternate")]
        z=json.loads(self.raw);z.update(format=b.P09_FORMAT,arm_ref="p09-bounded",children=[b.sha(x) for x in self.children],budget={k:v*10 for k,v in self.cost.items()})
        self.raw=c.canonical(z);self.anchor=b.sha(self.raw)
        b.open_arm(self.db,self.raw,self.anchor,self.path,**self.arm_args())
    # Inherited /1 tests assume a two-attempt aggregate budget and are
    # intentionally run separately, not with this larger bounded arm.
    def test_failure_reopen_and_aggregate(self):
        a,_=self.reserve(self.db,1,None)
        self.terminal(self.db,b.sha(b"1"),a,"FAILED")
        with self.assertRaisesRegex(ValueError,"child/recipe already reserved"):
            self.reserve(self.db,1,b.sha(a),identity=b.sha(b"new interval"))
        z,_=self.reserve(self.db,2,b.sha(a))
        self.terminal(self.db,b.sha(b"2"),z,"INTERRUPTED")
        with self.assertRaisesRegex(ValueError,"stage attempt bound"):
            self.reserve(self.db,3,b.sha(z))
        self.db.close()
        import unified
        self.db=unified.open_db(self.dbpath)
        self.assertEqual(self.reserve(self.db,2,None),(z,False))
        with self.assertRaisesRegex(ValueError,"stage attempt bound"):
            self.reserve(self.db,3,b.sha(z),identity=b.sha(b"new child segment"))
    def test_concurrent_reserve_and_authority(self):
        super().test_concurrent_reserve_and_authority()
    def test_interrupted_and_overrun(self):
        super().test_interrupted_and_overrun()
    def test_prepare_single_attempt(self):
        a,_=self.reserve(self.db,0,None)
        with self.assertRaisesRegex(ValueError,"stage attempt bound"):
            self.reserve(self.db,4,b.sha(a))
if __name__=="__main__":unittest.main()
