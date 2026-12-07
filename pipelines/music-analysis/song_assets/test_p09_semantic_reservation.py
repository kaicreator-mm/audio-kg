"""P06 real encoded local request plus actual /4 SQLite and process overlap."""
import json,pathlib,subprocess,sys,time,unittest,math,resource
import numpy as np
import unified
import sap_v2_contract as c
import pipeline_v2_trial as t
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import pipeline_v2_intent as p
import pipeline_v2_semantic_manual as manual
import p09_semantic_reservation as sem
from test_pipeline_v2_semantic_manual import Manual

class SemanticReservation(Manual):
    def setUp(self):
        super().setUp()
        self.blobs={}
        self.root=self.path.parent
        self.db=unified.open_db(self.root/"unified.sqlite")
        self.addCleanup(lambda:self.db.close())
        b.initialize(self.db)
        self.authority=self.put(b"fixture local request authority")
        self.cost=dict(wall_seconds=10,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=65536,provider_calls=0)
        self.children={}
        self.recipes={}
        for stage,task in (("prepare","R01"),("mix_cpu","R02A"),("demucs","R01Q"),("stem_cpu","R02B"),("semantic","R03Q")):
            recipe=self.put(c.canonical({"fixture_recipe":stage}));self.recipes[stage]=recipe
            cost=dict(self.cost,wall_seconds=60,provider_calls=1) if stage=="semantic" else self.cost
            card=self.put(c.canonical(dict(format="audio-kg-trial-card/1",task=task,stage=stage,recipe_sha256=recipe,source_sha256=self.source["content_sha256"],budget=cost,metrics=["fixture"],decision_rule="fixture")))
            self.children[stage]=t.freeze(self.path,self.source,stage,recipe,card,self.authority,cost,read_blob=self.blobs.get,admit=lambda _:True)
            self.put(self.children[stage])
        prior=p.load_intent(self.intent)
        draft=p.draft(self.source,"analysis",prior["budgets"],separation=False,semantic=True)
        self.intent=p.freeze(draft,{k:self.recipes[k] for k in draft["stages"]},{k:"2"*64 for k in draft["stages"]},prior["rights"],lambda *a:True,lambda *a:True)
        self.options=dict(self.opts(),qualify_recipe=lambda stage,recipe,decision:(stage,recipe,decision)==("semantic",self.recipes["semantic"],"2"*64))
        self.bundle=manual.prepare_request(*self.args(),**self.options)
        self.qh=b.sha(self.bundle["request"])
        self.arm=c.canonical(dict(format=b.OPTIONAL_FORMAT,kind="QUALIFICATION_ARM",source=self.source,arm_ref="p06-overlap",authority_sha256=self.authority,children=[b.sha(x) for x in self.children.values()],budget={k:sum(json.loads(x)["budget"][k] for x in self.children.values()) for k in b.KEYS}))
        self.anchor=b.sha(self.arm)
        self.admit=dict(read_blob=self.blobs.get,admit_arm=lambda x:x==self.arm,admit_child=lambda x:x in self.children.values(),admit_attempt=lambda _:True)
        b.open_arm(self.db,self.arm,self.anchor,self.path,read_blob=self.blobs.get,admit_arm=self.admit["admit_arm"])
        ch=self.children["prepare"]
        self.pid=b.sha(b"actual fixture prepare")
        self.pr,_=b.reserve(self.db,self.arm,self.anchor,self.path,ch,b.sha(ch),self.pid,None,**self.admit)
        ev=self.put(c.canonical({"prepared_sha256":b.sha(self.prepared),"fixture":"actual local P02 output"}))
        self.pt=b.finish(self.db,self.arm,self.anchor,self.path,self.pid,b.sha(self.pr),"DONE",dict(self.cost,output_bytes=len(self.prepared)),ev,read_blob=self.blobs.get,admit_arm=self.admit["admit_arm"],verify_terminal=lambda _:True)
        self.verify=lambda i,h,t0,ps:(i,h,t0,ps)==(self.pid,b.sha(self.pr),self.pt,b.sha(self.prepared))
    def put(self,raw):
        h=b.sha(raw);self.blobs[h]=raw;return h
    def reserve_sem(self,head,**over):
        child=self.children["semantic"];kw=dict(self.options,**self.admit,verify_prepare=self.verify);kw.update(over)
        return sem.reserve(self.db,self.arm,self.anchor,child,b.sha(child),head,self.bundle,self.qh,*self.args(),**kw)
    def test_verified_request_and_reopen(self):
        binding,r,new=self.reserve_sem(b.sha(self.pr));self.assertTrue(new)
        self.assertEqual(binding["request_sha256"],self.qh)
        self.assertEqual(binding["prepare_terminal_sha256"],b.sha(self.pt))
        self.assertEqual(json.loads(r)["identity_sha256"],b.sha(c.canonical(binding)))
        self.db.close();self.db=unified.open_db(self.root/"unified.sqlite")
        self.assertEqual(self.reserve_sem(None),(binding,r,False))
        with self.assertRaises(ValueError):self.reserve_sem(None,authorize_scope=lambda *a:False)
        with self.assertRaisesRegex(ValueError,"actual prepare authority"):self.reserve_sem(None,verify_prepare=lambda *a:False)
        self.bundle["audio"]+=b"x"
        with self.assertRaises(ValueError):self.reserve_sem(None)
        self.assertEqual(self.db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE arm=?",(self.anchor,)).fetchone()[0],2)
    def test_actual_local_overlap_and_failure(self):
        binding,r,new=self.reserve_sem(b.sha(self.pr));self.assertTrue(new)
        marker=self.root/"waiting";release=self.root/"release"
        # Local bounded process emulates a pending response, never a provider.
        code="import pathlib,sys,time; a,b=map(pathlib.Path,sys.argv[1:]); a.write_text('ready'); end=time.monotonic()+10; exec('while not b.exists() and time.monotonic()<end: time.sleep(.01)'); sys.exit(7)"
        proc=subprocess.Popen([sys.executable,"-c",code,str(marker),str(release)])
        try:
            deadline=time.monotonic()+5
            while not marker.exists() and time.monotonic()<deadline:time.sleep(.01)
            self.assertTrue(marker.exists());self.assertIsNone(proc.poll())
            child=self.children["mix_cpu"]
            scope=dict(track="mix",clock=dict(sample_rate_hz=16000,frame_count=16000,source_channels=1),start_frame=0,end_frame=16000)
            impl=self.put(b"actual FFT fixture");ev=self.put(b"fixture actual prepared samples")
            started=time.monotonic()
            def run():
                self.assertIsNone(proc.poll())
                x=np.asarray(self.samples).reshape(-1)
                return {"peak_hz":int(np.argmax(np.abs(np.fft.rfft(x))))}
            def measure(x):return dict(wall_seconds=math.ceil(time.monotonic()-started),host_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,gpu_bytes=0,output_bytes=len(c.canonical(x)),provider_calls=0)
            payload,term,ran=inv.invoke(self.db,self.arm,self.anchor,child,b.sha(child),self.path,scope,impl,[ev],{},b.sha(r),**self.admit,verify_inputs=lambda _:True,run=run,validate=lambda x:x=={"peak_hz":440},measure=measure,publish_evidence=self.put,verify_terminal=lambda _:True)
            self.assertTrue(ran);self.assertEqual(payload,{"peak_hz":440});self.assertIsNone(proc.poll())
            release.write_text("done")
            self.assertEqual(proc.wait(timeout=5),7)
            h=self.put(c.canonical({"local_exit":7,"provider_calls":0}))
            terminal=b.finish(self.db,self.arm,self.anchor,self.path,b.sha(c.canonical(binding)),b.sha(r),"FAILED",None,h,read_blob=self.blobs.get,admit_arm=self.admit["admit_arm"],verify_terminal=lambda _:True)
            self.assertEqual(json.loads(terminal)["state"],"FAILED")
            self.assertEqual(self.db.execute("SELECT state,count(*) FROM sap_v2_trial_reservation WHERE arm=? GROUP BY state ORDER BY state",(self.anchor,)).fetchall(),[("DONE",2),("FAILED",1)])
            self.assertEqual(self.reserve_sem(None),(binding,r,False))
        finally:
            if proc.poll() is None:proc.kill();proc.wait()

if __name__=="__main__":unittest.main()
