import concurrent.futures
import hashlib
import json
import pathlib
import tempfile
import threading
import unittest
import unified
import pipeline_v2_intent as p
import pipeline_v2_trial as t
import pipeline_v2_trial_budget as b
import sap_v2_contract as c

class TrialBudget(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name);self.path=self.root/"source.raw"
        self.path.write_bytes(b"synthetic actual SQLite trial source")
        self.source=p.source_identity(self.path,b.sha(self.path.read_bytes()),"fixture",{})
        self.blobs={};self.auth=self.put({"scope":"fixture only"})
        self.cost=dict(wall_seconds=10,host_bytes=10000,gpu_bytes=0,output_bytes=1000,provider_calls=0)
        self.children=[self.child("prepare","R01","static"),self.child("mix_cpu","R02A","primary"),
                       self.child("mix_cpu","R02A","supplement")]
        self.raw=c.canonical(dict(format=b.FORMAT,kind="QUALIFICATION_ARM",source=self.source,
             arm_ref="fixture-arm",authority_sha256=self.auth,children=[b.sha(x) for x in self.children],
             budget={k:v*2 for k,v in self.cost.items()}))
        self.anchor=b.sha(self.raw);self.dbpath=self.root/"unified.sqlite"
        self.db=unified.open_db(self.dbpath);self.addCleanup(lambda:self.db.close())
        b.initialize(self.db)
        b.open_arm(self.db,self.raw,self.anchor,self.path,**self.arm_args())
    def put(self,obj):
        raw=c.canonical(obj);h=b.sha(raw);self.blobs[h]=raw;return h
    def child(self,stage,task,label):
        recipe=self.put({"recipe":label})
        card=self.put(dict(format="audio-kg-trial-card/1",task=task,stage=stage,recipe_sha256=recipe,
                           source_sha256=self.source["content_sha256"],budget=self.cost,
                           metrics=["fixture"],decision_rule="fixture"))
        return t.freeze(self.path,self.source,stage,recipe,card,self.auth,self.cost,
                        read_blob=self.blobs.get,admit=lambda _:True)
    def arm_args(self):
        return dict(read_blob=self.blobs.get,admit_arm=lambda _:True)
    def reserve(self,db,i,head,identity=None,**override):
        child=self.children[i]
        args=dict(**self.arm_args(),admit_child=lambda _:True,admit_attempt=lambda _:True)
        args.update(override)
        return b.reserve(db,self.raw,self.anchor,self.path,child,b.sha(child),
                         identity or b.sha(str(i).encode()),head,**args)
    def terminal(self,db,identity,reservation,state,observed=None):
        ev=self.put({"fixture":state})
        return b.finish(db,self.raw,self.anchor,self.path,identity,b.sha(reservation),state,observed,ev,
                        **self.arm_args(),verify_terminal=lambda _:True)
    def test_failure_reopen_and_aggregate(self):
        first,created=self.reserve(self.db,0,None)
        self.assertTrue(created)
        self.terminal(self.db,b.sha(b"0"),first,"FAILED")
        self.db.close();self.db=unified.open_db(self.dbpath);b.initialize(self.db)
        b.open_arm(self.db,self.raw,self.anchor,self.path,**self.arm_args())
        self.assertEqual(self.reserve(self.db,0,None),(first,False))
        second,created=self.reserve(self.db,1,b.sha(first))
        self.assertTrue(created)
        self.terminal(self.db,b.sha(b"1"),second,"DONE",self.cost)
        with self.assertRaisesRegex(ValueError,"arm aggregate budget"):
            self.reserve(self.db,2,b.sha(second))
        obj=json.loads(self.raw);obj["budget"]["wall_seconds"]+=1;changed=c.canonical(obj)
        with self.assertRaisesRegex(ValueError,"arm lineage already bound"):
            b.open_arm(self.db,changed,b.sha(changed),self.path,**self.arm_args())
        self.assertEqual(self.db.execute("SELECT count(*) FROM sap_v2_trial_reservation").fetchone()[0],2)
    def test_concurrent_reserve_and_authority(self):
        first,_=self.reserve(self.db,0,None)
        gate=threading.Barrier(2)
        def run(i):
            db=unified.open_db(self.dbpath)
            try:
                gate.wait(timeout=10)
                try:return ("ok",self.reserve(db,i,b.sha(first))[0])
                except ValueError as e:return ("rejected",str(e))
            finally:db.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            results=list(ex.map(run,(1,2)))
        self.assertEqual(sorted(x[0] for x in results),["ok","rejected"])
        self.assertIn(("rejected","stale arm head"),results)
        self.assertEqual(self.db.execute("SELECT count(*) FROM sap_v2_trial_reservation").fetchone()[0],2)
        with self.assertRaisesRegex(ValueError,"trial not admitted"):
            self.reserve(self.db,0,None,admit_child=lambda _:False)
        with self.assertRaisesRegex(ValueError,"attempt not admitted"):
            self.reserve(self.db,0,None,admit_attempt=lambda _:False)
        self.path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"source bytes"):
            self.reserve(self.db,0,None)
    def test_interrupted_and_overrun(self):
        first,_=self.reserve(self.db,0,None)
        terminal=self.terminal(self.db,b.sha(b"0"),first,"INTERRUPTED")
        self.assertEqual(json.loads(terminal)["state"],"INTERRUPTED")
        self.assertEqual(self.reserve(self.db,0,None),(first,False))
        second,_=self.reserve(self.db,1,b.sha(first))
        observed=dict(self.cost,wall_seconds=11)
        result=self.terminal(self.db,b.sha(b"1"),second,"DONE",observed)
        self.assertEqual(json.loads(result)["state"],"OVERRUN")
        with self.assertRaisesRegex(ValueError,"arm has resource overrun"):
            self.reserve(self.db,2,b.sha(second))
if __name__=="__main__":unittest.main()
