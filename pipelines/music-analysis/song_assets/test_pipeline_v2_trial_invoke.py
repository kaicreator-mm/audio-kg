import json
import math
import pathlib
import resource
import tempfile
import time
import unittest
import numpy as np
import unified
import pipeline_v2_trial as t
import pipeline_v2_intent as p
import pipeline_v2_trial_budget as b
import pipeline_v2_trial_invoke as v
import sap_v2_contract as c

class Invoke(unittest.TestCase):
    def test_real_cpu_stage_and_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);path=root/"synthetic.f32"
            x=np.sin(2*np.pi*440*np.arange(16000)/16000).astype("<f4")
            path.write_bytes(x.tobytes())
            source=p.source_identity(path,b.sha(path.read_bytes()),"synthetic-dsp",{})
            blobs={}
            def put(raw):
                h=b.sha(raw);blobs[h]=raw;return h
            authority=put(b"fixture authority");impl=put(b"fixture actual FFT method")
            ev=put(b"synthetic native clock 16000")
            cost=dict(wall_seconds=10,host_bytes=512*1024**2,gpu_bytes=0,output_bytes=1024,provider_calls=0)
            def child(label):
                recipe=put(c.canonical({"recipe":label}))
                card=put(c.canonical(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",
                      recipe_sha256=recipe,source_sha256=source["content_sha256"],budget=cost,
                      metrics=["peak frequency"],decision_rule="fixture")))
                return t.freeze(path,source,"mix_cpu",recipe,card,authority,cost,read_blob=blobs.get,admit=lambda _:True)
            child1=child("fft-primary");child2=child("fft-supplement")
            raw=c.canonical(dict(format=b.FORMAT,kind="QUALIFICATION_ARM",source=source,arm_ref="fixture",
                authority_sha256=authority,children=[b.sha(child1),b.sha(child2)],budget={k:2*n for k,n in cost.items()}))
            anchor=b.sha(raw)
            db=unified.open_db(root/"unified.sqlite")
            b.initialize(db);b.open_arm(db,raw,anchor,path,read_blob=blobs.get,admit_arm=lambda _:True)
            scope=dict(track="mix",clock=dict(sample_rate_hz=16000,frame_count=16000,source_channels=1),
                       start_frame=0,end_frame=16000)
            runs=[];start=[0]
            def run():
                runs.append(1);start[0]=time.monotonic()
                samples=np.fromfile(path,dtype="<f4")
                hz=int(np.argmax(np.abs(np.fft.rfft(samples))))
                return {"peak_hz":hz}
            def measure(payload):
                return dict(wall_seconds=math.ceil(time.monotonic()-start[0]),
                    host_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,gpu_bytes=0,
                    output_bytes=len(c.canonical(payload)),provider_calls=0)
            args=dict(read_blob=blobs.get,admit_arm=lambda _:True,admit_child=lambda _:True,
                      admit_attempt=lambda _:True,verify_inputs=lambda _:True,run=run,
                      validate=lambda x:x=={"peak_hz":440},measure=measure,publish_evidence=put,
                      verify_terminal=lambda _:True)
            def invoke(ch,head,**kw):
                return v.invoke(db,raw,anchor,ch,b.sha(ch),path,scope,impl,[ev],{},head,**dict(args,**kw))
            try:
                payload,term,ran=invoke(child1,None)
                self.assertTrue(ran);self.assertEqual(payload,{"peak_hz":440})
                self.assertGreater(json.loads(term)["observed"]["host_bytes"],0)
                head=json.loads(term)["reservation_sha256"]
                payload2,term2,ran=invoke(child1,None)
                self.assertFalse(ran);self.assertEqual((payload2,term2),(payload,term))
                self.assertEqual(len(runs),1)
                _,_,ran=invoke(child2,head)
                self.assertTrue(ran);self.assertEqual(len(runs),2)
                self.assertEqual(db.execute("SELECT count(*) FROM stage WHERE name=?",(v.NAME,)).fetchone()[0],2)
                self.assertEqual(db.execute("SELECT count(*) FROM sap_v2_trial_reservation").fetchone()[0],2)
                with self.assertRaisesRegex(ValueError,"trial input authority"):
                    invoke(child1,None,verify_inputs=lambda _:False)
            finally:db.close()
if __name__=="__main__":unittest.main()
