"""Two actual source arms, stage-major admission and conservative backpressure."""
import json,math,pathlib,tempfile,unittest,time,resource
import numpy as np
import unified
import sap_v2_contract as c
import pipeline_v2_intent as p
import pipeline_v2_trial as t
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as inv
import p09_stage_major_admission as sched

class Batch(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name);self.db=unified.open_db(self.root/"unified.sqlite")
        self.addCleanup(lambda:self.db.close());b.initialize(self.db)
        self.blobs={};self.arms=[];self.calls=[]
        self.cost=dict(wall_seconds=15,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=65536,provider_calls=0)
        for freq in (440,660):
            path=self.root/(str(freq)+".f32");path.write_bytes(np.sin(2*np.pi*freq*np.arange(8000)/8000).astype("<f4").tobytes())
            source=p.source_identity(path,b.sha(path.read_bytes()),str(freq),{})
            authority=self.put(c.canonical(dict(fixture=freq)))
            children={}
            for stage,task in (("prepare","R01"),("mix_cpu","R02A"),("demucs","R01Q"),("stem_cpu","R02B"),("semantic","R03Q")):
                cost=dict(self.cost,provider_calls=1) if stage=="semantic" else dict(self.cost,gpu_bytes=1024) if stage=="demucs" else self.cost
                recipe=self.put(c.canonical(dict(stage=stage,freq=freq)))
                card=self.put(c.canonical(dict(format="audio-kg-trial-card/1",task=task,stage=stage,recipe_sha256=recipe,source_sha256=source["content_sha256"],budget=cost,metrics=["fixture"],decision_rule="fixture")))
                children[stage]=t.freeze(path,source,stage,recipe,card,authority,cost,read_blob=self.blobs.get,admit=lambda _:True)
                self.put(children[stage])
            arm=c.canonical(dict(format=b.OPTIONAL_FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="batch",authority_sha256=authority,children=[b.sha(x) for x in children.values()],budget={k:sum(json.loads(x)["budget"][k] for x in children.values()) for k in b.KEYS}))
            anchor=b.sha(arm);b.open_arm(self.db,arm,anchor,path,read_blob=self.blobs.get,admit_arm=lambda x:x==arm)
            self.arms.append(dict(arm=arm,anchor=anchor,path=path,children=children,freq=freq))
    def put(self,raw):
        h=b.sha(raw);self.blobs[h]=raw;return h
    def entry(self,a,stage):
        return dict(arm=a["arm"],anchor=a["anchor"],path=a["path"],child=a["children"][stage],read_blob=self.blobs.get,admit_arm=lambda x:x==a["arm"],admit_child=lambda x:x==a["children"][stage])
    def select(self,stage,*,slots=None,capacity=None,max_batch=2,arms=None):
        return sched.select(self.db,[self.entry(a,stage) for a in (self.arms if arms is None else arms)],stage,slots=slots or dict(cpu=2,gpu=1,provider=1),capacity=capacity or dict(host_bytes=2*self.cost["host_bytes"],gpu_bytes=1024,output_bytes=2*self.cost["output_bytes"]),max_batch=max_batch)
    def actual(self,a,stage,row):
        child=a["children"][stage];path=a["path"];args=dict(read_blob=self.blobs.get,admit_arm=lambda x:x==a["arm"],admit_child=lambda x:x==child)
        scope=dict(track="mix",clock=dict(sample_rate_hz=8000,frame_count=8000,source_channels=1),start_frame=0,end_frame=8000)
        impl=self.put(b"actual FFT");ev=self.put(path.read_bytes());start=time.monotonic()
        def run():
            self.calls.append((stage,a["freq"]))
            x=np.fromfile(path,dtype="<f4")
            return {"peak_hz":int(np.argmax(np.abs(np.fft.rfft(x))))}
        result,term,new=inv.invoke(self.db,a["arm"],a["anchor"],child,b.sha(child),path,scope,impl,[ev],{},row["expected_head"],**args,admit_attempt=lambda _:True,verify_inputs=lambda _:True,run=run,validate=lambda x:x=={"peak_hz":a["freq"]},measure=lambda x:dict(wall_seconds=math.ceil(time.monotonic()-start),host_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,gpu_bytes=0,output_bytes=len(c.canonical(x)),provider_calls=0),publish_evidence=self.put,verify_terminal=lambda _:True)
        self.assertTrue(new);self.assertEqual(result["peak_hz"],a["freq"])
    def test_actual_stage_major_and_backpressure(self):
        self.assertEqual([x["reason"] for x in self.select("mix_cpu")["blocked"]],["DEPENDENCY"]*2)
        limited=self.select("prepare",max_batch=1);self.assertEqual(len(limited["ready"]),1);self.assertEqual(limited["blocked"][0]["reason"],"BACKPRESSURE")
        for a in self.arms:
            row=self.select("prepare",arms=[a])["ready"][0]
            self.actual(a,"prepare",row)
        self.assertEqual(len(self.select("prepare")["ready"]),0)
        # Hold one actual provider reservation in the first source arm; no dispatch.
        a=self.arms[0];ch=a["children"]["semantic"];row=self.select("semantic",arms=[a])["ready"][0]
        sem,new=b.reserve(self.db,a["arm"],a["anchor"],a["path"],ch,b.sha(ch),b.sha(b"pending"),row["expected_head"],read_blob=self.blobs.get,admit_arm=lambda _:True,admit_child=lambda _:True,admit_attempt=lambda _:True,admit_semantic=lambda _:True)
        self.assertTrue(new)
        selected=self.select("mix_cpu");self.assertEqual(len(selected["ready"]),1);self.assertEqual(selected["blocked"][0]["reason"],"BACKPRESSURE")
        self.actual(a,"mix_cpu",selected["ready"][0])
        self.db.close();self.db=unified.open_db(self.root/"unified.sqlite")
        self.assertEqual(self.select("semantic")["blocked"][0]["reason"],"EXISTING_RESERVED")
        self.assertEqual(self.select("semantic")["blocked"][1]["reason"],"BACKPRESSURE")
        selected=self.select("mix_cpu");self.assertEqual(len(selected["ready"]),1);self.actual(self.arms[1],"mix_cpu",selected["ready"][0])
        self.assertEqual(self.calls,[("prepare",440),("prepare",660),("mix_cpu",440),("mix_cpu",660)])
        self.assertEqual(len(self.select("demucs")["ready"]),1)
        self.assertEqual([x["reason"] for x in self.select("stem_cpu")["blocked"]],["DEPENDENCY"]*2)
    def test_stale_head_and_duplicate_source(self):
        a=self.arms[0];row=self.select("prepare",arms=[a])["ready"][0];self.actual(a,"prepare",row)
        e=self.entry(a,"mix_cpu")
        with self.assertRaisesRegex(ValueError,"stage-major admission"):sched.require_ready(self.db,e["arm"],e["anchor"],e["path"],e["child"],None,read_blob=e["read_blob"],admit_arm=e["admit_arm"],admit_child=e["admit_child"])
        with self.assertRaisesRegex(ValueError,"distinct admitted arms"):self.select("mix_cpu",arms=[a,a])
        with self.assertRaisesRegex(ValueError,"slots"):self.select("demucs",slots=dict(cpu=2,gpu=2,provider=1))
if __name__=="__main__":unittest.main()
