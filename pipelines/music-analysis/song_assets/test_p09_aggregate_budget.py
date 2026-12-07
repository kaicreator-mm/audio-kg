"""Actual SQLite aggregate DAG and bounded Linux process controls.
GPU stage in this fixture is a synthetic reservation/terminal, not inference.
"""
import json,os,sys,unittest
import sap_v2_contract as c
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import pipeline_v2_trial_failure as failure
from pipeline_v2_local_process import run_json,Limits
import unified
from test_pipeline_v2_trial_budget import TrialBudget

class Aggregate(TrialBudget):
    def setUp(self):
        super().setUp()
        self.children=[self.child("prepare","R01","prepare"),self.child("mix_cpu","R02A","mix"),self.child("demucs","R01Q","demucs"),self.child("stem_cpu","R02B","stem"),self.child("mix_cpu","R02A","supplement")]
        for raw in self.children:self.blobs[b.sha(raw)]=raw
        z=json.loads(self.raw);z.update(format=b.AGGREGATE_FORMAT,arm_ref="aggregate-fixture",children=[b.sha(x) for x in self.children],budget={k:v*5 for k,v in self.cost.items()})
        self.raw=c.canonical(z);self.anchor=b.sha(self.raw)
        b.open_arm(self.db,self.raw,self.anchor,self.path,**self.arm_args())
    def test_actual_dependency_chain_and_reopen(self):
        for i in (1,2,3):
            with self.assertRaisesRegex(ValueError,"prerequisite not DONE"):self.reserve(self.db,i,None)
        a,_=self.reserve(self.db,0,None)
        with self.assertRaisesRegex(ValueError,"prerequisite not DONE"):self.reserve(self.db,2,b.sha(a))
        self.terminal(self.db,b.sha(b"0"),a,"DONE",self.cost)
        m,_=self.reserve(self.db,1,b.sha(a));self.terminal(self.db,b.sha(b"1"),m,"DONE",self.cost)
        g,_=self.reserve(self.db,2,b.sha(m))
        with self.assertRaisesRegex(ValueError,"prerequisite not DONE"):self.reserve(self.db,3,b.sha(g))
        self.terminal(self.db,b.sha(b"2"),g,"DONE",self.cost) # synthetic GPU ledger terminal
        s,_=self.reserve(self.db,3,b.sha(g));self.terminal(self.db,b.sha(b"3"),s,"DONE",self.cost)
        self.db.close();self.db=unified.open_db(self.dbpath)
        for i,r in enumerate((a,m,g,s)):self.assertEqual(self.reserve(self.db,i,None),(r,False))
        self.assertEqual(self.db.execute("SELECT count(*) FROM sap_v2_trial_reservation WHERE arm=? AND state='DONE'",(self.anchor,)).fetchone()[0],4)
    def test_failed_prepare_blocks_dependents(self):
        a,_=self.reserve(self.db,0,None);self.terminal(self.db,b.sha(b"0"),a,"FAILED")
        for i in (1,2,3):
            with self.assertRaisesRegex(ValueError,"prerequisite not DONE"):self.reserve(self.db,i,b.sha(a))
    def test_missing_or_changed_dependency_evidence(self):
        a,_=self.reserve(self.db,0,None);t=self.terminal(self.db,b.sha(b"0"),a,"DONE",self.cost)
        self.blobs[json.loads(t)["evidence_sha256"]]=b"changed"
        with self.assertRaisesRegex(ValueError,"prerequisite evidence drift"):self.reserve(self.db,2,b.sha(a))
    def test_actual_failed_cpu_terminal(self):
        # A genuine bounded child failure, not a fixture measurement.
        # Budget is enlarged for this separate admitted /3 arm.
        self.cost=dict(wall_seconds=5,host_bytes=256*1024**2,gpu_bytes=0,output_bytes=65536,provider_calls=0)
        self.set_actual_arm()
        child=self.children[0];ch=b.sha(child)
        scope=dict(track="mix",clock=dict(sample_rate_hz=8000,frame_count=8000,source_channels=1),start_frame=0,end_frame=8000)
        impl=self.put({"impl":"actual failure fixture"});evidence=[self.put({"scope":"actual fixture"})]
        args=dict(**self.arm_args(),admit_child=lambda raw:raw==child)
        inp=inv.inputs(self.raw,self.anchor,child,ch,self.path,scope,impl,evidence,{},**args);ident=unified.identity(inv.NAME,inp);calls=[]
        def publish(raw):
            h=b.sha(raw);self.blobs[h]=raw;return h
        def run():
            o=run_json([sys.executable,"-c","from pathlib import Path; Path('scratch').write_bytes(b'x'*8192); raise SystemExit(7)"],cwd=str(self.root),env=dict(os.environ,CUDA_VISIBLE_DEVICES=""),limits=Limits(5,256*1024**2,4096,65536))
            o["retained_new_pcm_bytes"]=(self.root/"scratch").stat().st_size;calls.append(o);raise failure.ProcessFailure(o)
        def call():
            return inv.invoke(self.db,self.raw,self.anchor,child,ch,self.path,scope,impl,evidence,{},None,**args,
                admit_attempt=lambda x:json.loads(x)["identity_sha256"]==ident,verify_inputs=lambda x:x==c.canonical(inp),
                run=run,validate=lambda x:True,measure=lambda x:self.cost,publish_evidence=publish,verify_terminal=lambda t:True)
        with self.assertRaises(failure.ProcessFailure):call()
        row=self.db.execute("SELECT state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND identity=?",(self.anchor,ident)).fetchone()
        self.assertEqual(row[0],"FAILED");t=json.loads(row[1]);self.assertEqual(t["observed"]["output_bytes"],8192)
        self.assertEqual(json.loads(self.blobs[t["evidence_sha256"]])["format"],"audio-kg-local-failure-evidence/2")
        self.db.close();self.db=unified.open_db(self.dbpath)
        with self.assertRaisesRegex(ValueError,"not reusable"):call()
        self.assertEqual(len(calls),1)
    def set_actual_arm(self):
        self.children=[self.child(stage,task,stage+"-actual") for stage,task in (("prepare","R01"),("mix_cpu","R02A"),("demucs","R01Q"),("stem_cpu","R02B"))]
        for raw in self.children:self.blobs[b.sha(raw)]=raw
        z=json.loads(self.raw);z.update(arm_ref="aggregate-actual-failure",children=[b.sha(x) for x in self.children],budget={k:v*4 for k,v in self.cost.items()})
        self.raw=c.canonical(z);self.anchor=b.sha(self.raw);b.open_arm(self.db,self.raw,self.anchor,self.path,**self.arm_args())
if __name__=="__main__":unittest.main()
