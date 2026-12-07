"""Actual controller process exit at three durable boundaries.
Constructed local FFT fixture, no GPU, external provider or real-song truth.
"""
import json,os,pathlib,sys,tempfile,unittest,subprocess
import sap_v2_contract as c
import pipeline_v2_intent as intent
import pipeline_v2_trial as trial
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import pipeline_v2_local_process as lp
import p09_trial_recovery as recovery
import unified
P=pathlib.Path
COST=dict(wall_seconds=10,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=65536,provider_calls=0)
SCOPE=dict(track="mix",clock=dict(sample_rate_hz=8000,frame_count=8000,source_channels=1),start_frame=0,end_frame=8000)

class Fixture:
    def __init__(self,root):
        self.root=P(root);self.path=self.root/"source.raw";self.store=self.root/"objects"
        self.source=intent.source_identity(self.path,c.file_sha(self.path),"fixture-interruption",{})
        self.raw=(self.root/"arm.json").read_bytes();self.anchor=b.sha(self.raw)
        self.children=[self.read(x) for x in json.loads(self.raw)["children"]]
        self.impl=self.put(b"actual FFT fixture worker");self.evidence=self.put(b"constructed 440hz only")
        self.db=unified.open_db(self.root/"unified.sqlite");b.initialize(self.db);recovery.initialize(self.db)
    @classmethod
    def create(cls,root,cost=COST):
        root=P(root);(root/"objects").mkdir()
        import numpy as np
        (root/"source.raw").write_bytes(np.sin(2*np.pi*440*np.arange(8000)/8000).astype("<f4").tobytes())
        def put(raw):
            h=b.sha(raw);(root/"objects"/h).write_bytes(raw);return h
        source=intent.source_identity(root/"source.raw",c.file_sha(root/"source.raw"),"fixture-interruption",{})
        auth=put(b"constructed local fixture authority")
        children=[]
        for stage,task in (("prepare","R01"),("mix_cpu","R02A"),("demucs","R01Q"),("stem_cpu","R02B")):
            rec=put(c.canonical(dict(stage=stage,scope=SCOPE)))
            card=put(c.canonical(dict(format="audio-kg-trial-card/1",task=task,stage=stage,recipe_sha256=rec,source_sha256=source["content_sha256"],budget=cost,metrics=["FFT"],decision_rule="fixture only")))
            child=trial.freeze(root/"source.raw",source,stage,rec,card,auth,cost,read_blob=lambda h:(root/"objects"/h).read_bytes(),admit=lambda x:True)
            children.append(put(child))
        raw=c.canonical(dict(format=b.AGGREGATE_FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="interrupt-fixture",authority_sha256=auth,children=children,budget={k:4*v for k,v in cost.items()}))
        (root/"arm.json").write_bytes(raw);f=cls(root);b.open_arm(f.db,raw,f.anchor,f.path,**f.args());return f
    def read(self,h):return (self.store/h).read_bytes()
    def put(self,raw):
        h=b.sha(raw);p=self.store/h
        if not p.exists():
            with p.open("xb") as out:out.write(raw);out.flush();os.fsync(out.fileno())
        c.need(p.read_bytes()==raw,"fixture object");return h
    def args(self):return dict(read_blob=self.read,admit_arm=lambda x:x==self.raw)
    def inp(self,i,pr):
        ch=self.children[i];return inv.inputs(self.raw,self.anchor,ch,b.sha(ch),self.path,SCOPE,self.impl,[self.evidence],pr,**self.args(),admit_child=lambda x:x==ch)
    def invoke(self,i,head,pr,mode="normal"):
        ch=self.children[i];inp=self.inp(i,pr);ident=unified.identity(inv.NAME,inp);runs=[]
        def run():
            if mode=="before_compute":os._exit(74)
            code="import numpy as np,sys,json; x=np.fromfile(sys.argv[1],dtype='<f4'); print(json.dumps({'peak_hz':int(np.argmax(abs(np.fft.rfft(x))))}))"
            out=lp.run_json([sys.executable,"-c",code,str(self.path)],cwd=self.root,env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1"),limits=lp.Limits(10,COST["host_bytes"],4096,65536))
            c.need(out["status"]=="DONE","actual FFT worker")
            runs.append(out)
            with (self.root/"dispatch.log").open("a") as p:p.write(str(i)+"\n");p.flush();os.fsync(p.fileno())
            return out["payload"]
        def measure(z):
            o=runs[-1];return dict(wall_seconds=o["wall_seconds_ceiling"],host_bytes=o["wait4_peak_rss_bytes"],gpu_bytes=0,output_bytes=len(c.canonical(z)),provider_calls=0)
        if mode=="after_payload":
            b.finish=lambda *args,**kw:os._exit(73)
        elif mode=="before_payload":
            save=recovery.save
            def stop(*args,**kw):save(*args,**kw);os._exit(75)
            recovery.save=stop
        return inv.invoke(self.db,self.raw,self.anchor,ch,b.sha(ch),self.path,SCOPE,self.impl,[self.evidence],pr,head,**self.args(),
            admit_child=lambda x:x==ch,admit_attempt=lambda x:json.loads(x)["identity_sha256"]==ident,verify_inputs=lambda x:x==c.canonical(inp),
            run=run,validate=lambda z:z=={"peak_hz":440},measure=measure,publish_evidence=self.put,verify_terminal=lambda x:True,durable_checkpoint=True)
    def reconcile(self,mode,retired,**override):
        inp=self.inp(0,{});ident=unified.identity(inv.NAME,inp)
        res=self.db.execute("SELECT receipt FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(self.anchor,ident)).fetchone()[0]
        args=dict(**self.args(),verify_inputs=lambda x:x==c.canonical(inp),verify_retired=lambda a,i,h:retired=={"after_payload":73,"before_compute":74,"before_payload":75}[mode] and (a,i,h)==(self.anchor,ident,res),
            verify_checkpoint=lambda cb,ev:True,validate=lambda z:z=={"peak_hz":440},publish_evidence=self.put,verify_terminal=lambda t:True)
        args.update(override)
        return recovery.reconcile(self.db,self.raw,self.anchor,self.path,inp,res,**args)

class Interruptions(unittest.TestCase):
    def setup_run(self,mode,cost=COST):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);root=P(tmp.name);f=Fixture.create(root,cost);f.db.close()
        p=subprocess.run([sys.executable,str(P(__file__).resolve()),"child",str(root),mode],env=dict(os.environ,CUDA_VISIBLE_DEVICES=""),timeout=30,capture_output=True)
        self.assertEqual(p.returncode,{"after_payload":73,"before_compute":74,"before_payload":75}[mode],p.stderr.decode())
        f=Fixture(root);self.addCleanup(f.db.close)
        self.assertEqual(f.db.execute("SELECT state FROM sap_v2_trial_reservation WHERE arm=?",(f.anchor,)).fetchall(),[("RESERVED",)])
        return f,p.returncode
    def test_committed_payload_recovers_and_continues_same_arm(self):
        f,code=self.setup_run("after_payload")
        with self.assertRaisesRegex(ValueError,"not reusable"):f.invoke(0,None,{})
        with self.assertRaisesRegex(ValueError,"retired authority"):f.reconcile("after_payload",code,verify_retired=lambda *a:False)
        with self.assertRaisesRegex(ValueError,"checkpoint authority"):f.reconcile("after_payload",code,verify_checkpoint=lambda *a:False)
        z,t=f.reconcile("after_payload",code)
        self.assertEqual(z,{"peak_hz":440});self.assertEqual(json.loads(t)["state"],"DONE")
        self.assertEqual(f.reconcile("after_payload",code),(z,t))
        self.assertEqual(f.invoke(0,None,{}),(z,t,False))
        pr=dict(prepare_payload=f.put(c.canonical(z)),prepare_terminal=f.put(t))
        _,t2,ran=f.invoke(1,json.loads(t)["reservation_sha256"],pr)
        self.assertTrue(ran);self.assertEqual(json.loads(t2)["state"],"DONE")
        self.assertEqual((f.root/"dispatch.log").read_text().splitlines(),["0","1"])
        self.assertEqual(f.db.execute("SELECT state FROM sap_v2_trial_reservation ORDER BY sequence").fetchall(),[("DONE",),("DONE",)])
    def test_no_compute_interrupted_and_blocks_dependent(self):
        f,code=self.setup_run("before_compute")
        z,t=f.reconcile("before_compute",code);self.assertIsNone(z);self.assertIsNone(json.loads(t)["observed"])
        self.assertEqual(json.loads(t)["state"],"INTERRUPTED")
        with self.assertRaisesRegex(ValueError,"prerequisite not DONE"):f.invoke(1,json.loads(t)["reservation_sha256"],{})
        with self.assertRaisesRegex(ValueError,"not reusable"):f.invoke(0,None,{})
        self.assertFalse((f.root/"dispatch.log").exists())
    def test_measured_checkpoint_without_payload_never_done(self):
        f,code=self.setup_run("before_payload")
        z,t=f.reconcile("before_payload",code)
        self.assertIsNone(z);self.assertEqual(json.loads(t)["state"],"INTERRUPTED")
        self.assertGreater(json.loads(t)["observed"]["host_bytes"],0)
        self.assertEqual((f.root/"dispatch.log").read_text().splitlines(),["0"])
        self.assertEqual(f.db.execute("SELECT count(*) FROM stage").fetchone()[0],0)
    def test_measured_overrun_never_consumable(self):
        f,code=self.setup_run("after_payload",dict(COST,output_bytes=1))
        z,t=f.reconcile("after_payload",code)
        self.assertIsNone(z);self.assertEqual(json.loads(t)["state"],"OVERRUN")
        self.assertGreater(json.loads(t)["observed"]["output_bytes"],1)
        with self.assertRaisesRegex(ValueError,"not reusable"):f.invoke(0,None,{})
        with self.assertRaisesRegex(ValueError,"resource overrun"):f.invoke(1,json.loads(t)["reservation_sha256"],{})
        self.assertEqual((f.root/"dispatch.log").read_text().splitlines(),["0"])
    def test_tampered_checkpoint_stays_reserved(self):
        f,code=self.setup_run("after_payload")
        row=f.db.execute("SELECT evidence FROM sap_v2_trial_checkpoint").fetchone()
        (f.store/row[0]).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError,"checkpoint evidence"):f.reconcile("after_payload",code)
        self.assertEqual(f.db.execute("SELECT state FROM sap_v2_trial_reservation").fetchone()[0],"RESERVED")
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="child":
        f=Fixture(P(sys.argv[2]));f.invoke(0,None,{},sys.argv[3]);raise AssertionError("expected real controller exit")
    unittest.main()
