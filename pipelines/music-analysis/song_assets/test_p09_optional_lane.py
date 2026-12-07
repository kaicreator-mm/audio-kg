"""Actual SQLite optional-lane scheduling; no provider transport or inference."""
import json,unittest
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import unified
from test_pipeline_v2_trial_budget import TrialBudget

class OptionalLane(TrialBudget):
    def setUp(self):
        super().setUp()
        self.children=[self.child(s,t,s) for s,t in (("prepare","R01"),("mix_cpu","R02A"),("demucs","R01Q"),("stem_cpu","R02B"))]
        old=self.cost;self.semantic_cost=dict(old,provider_calls=1)
        self.cost=self.semantic_cost
        self.children.append(self.child("semantic","R03Q","optional"))
        self.cost=old
        for raw in self.children:self.blobs[b.sha(raw)]=raw
        z=json.loads(self.raw);z.update(format=b.OPTIONAL_FORMAT,arm_ref="optional-fixture",children=[b.sha(x) for x in self.children],budget={k:sum(json.loads(x)["budget"][k] for x in self.children) for k in b.KEYS})
        self.raw=c.canonical(z);self.anchor=b.sha(self.raw)
        b.open_arm(self.db,self.raw,self.anchor,self.path,**self.arm_args())
    def sem(self,head,**kw):
        return self.reserve(self.db,4,head,**dict({"admit_semantic":lambda x:json.loads(x)["stage"]=="semantic"},**kw))
    def prep(self):
        a,_=self.reserve(self.db,0,None)
        self.terminal(self.db,b.sha(b"0"),a,"DONE",self.cost)
        return b.sha(a)
    def test_optional_preflight_and_prepare_dependency(self):
        with self.assertRaisesRegex(ValueError,"preflight authority"):self.reserve(self.db,4,None)
        with self.assertRaisesRegex(ValueError,"prerequisite not DONE"):self.sem(None)
        h=self.prep()
        with self.assertRaisesRegex(ValueError,"preflight authority"):self.sem(h,admit_semantic=lambda _:False)
        self.assertTrue(self.sem(h)[1])
    def test_optional_pending_and_failed_native_continues(self):
        h=self.prep();sem,new=self.sem(h);self.assertTrue(new)
        m,_=self.reserve(self.db,1,b.sha(sem))
        self.terminal(self.db,b.sha(b"1"),m,"DONE",self.cost)
        self.terminal(self.db,b.sha(b"4"),sem,"FAILED")
        g,_=self.reserve(self.db,2,b.sha(m))
        self.terminal(self.db,b.sha(b"2"),g,"DONE",self.cost)
        s,_=self.reserve(self.db,3,b.sha(g))
        self.terminal(self.db,b.sha(b"3"),s,"DONE",self.cost)
        self.db.close();self.db=unified.open_db(self.dbpath)
        self.assertEqual(self.sem(None),(sem,False))
        self.assertEqual(self.db.execute("SELECT state,count(*) FROM sap_v2_trial_reservation WHERE arm=? GROUP BY state ORDER BY state",(self.anchor,)).fetchall(),[("DONE",4),("FAILED",1)])
        with self.assertRaisesRegex(ValueError,"aggregate budget|stage attempt bound"):self.reserve(self.db,4,b.sha(s),identity=b.sha(b"repeat"),admit_semantic=lambda _:True)
    def test_optional_budget_cannot_starve_native(self):
        z=json.loads(self.raw);z["arm_ref"]="insufficient";z["budget"]["wall_seconds"]-=1
        raw=c.canonical(z)
        with self.assertRaisesRegex(ValueError,"full child budget"):b.open_arm(self.db,raw,b.sha(raw),self.path,**self.arm_args())
    def test_optional_done_evidence_is_not_native_dependency(self):
        h=self.prep();sem,_=self.sem(h)
        ev=self.put({"fixture":"semantic DONE","scope":"distinct optional receipt"})
        terminal=b.finish(self.db,self.raw,self.anchor,self.path,b.sha(b"4"),b.sha(sem),"DONE",self.semantic_cost,ev,**self.arm_args(),verify_terminal=lambda _:True)
        native_ev=self.put({"fixture":"DONE"})
        self.assertNotEqual(ev,native_ev)
        self.blobs[json.loads(terminal)["evidence_sha256"]]=b"unavailable optional receipt"
        # Native stage must not consume the optional evidence. A consumer of
        # semantic results still has to independently verify its receipt.
        self.assertTrue(self.reserve(self.db,1,b.sha(sem))[1])
    def test_legacy_aggregate_rejects_semantic(self):
        z=json.loads(self.raw);z.update(format=b.AGGREGATE_FORMAT,arm_ref="legacy-extra")
        raw=c.canonical(z)
        with self.assertRaisesRegex(ValueError,"aggregate child scope"):b.open_arm(self.db,raw,b.sha(raw),self.path,**self.arm_args())
if __name__=="__main__":unittest.main()
