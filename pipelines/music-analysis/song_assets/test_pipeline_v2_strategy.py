import json
import unittest
import pipeline_v2_intent as p
import pipeline_v2_strategy as s
import sap_v2_contract as c

class Strategy(unittest.TestCase):
    def test_finite_choice_chain(self):
        h="1"*64; q="2"*64; alt="3"*64
        source=dict(content_sha256=h,bytes=10,source_ref="fixture",group={})
        budgets=dict(cpu_seconds=30,gpu_seconds=10,storage_bytes=1000,
                     provider_calls=0,provider_timeout_seconds=0)
        draft=p.draft(source,"analysis",budgets,separation=False,semantic=False)
        data=p.freeze(draft,{k:h for k in draft["stages"]},{k:q for k in draft["stages"]},
                      {"analysis":h},lambda *a:True,lambda *a:True)
        anchor=s.sha(data)
        blobs={}
        def pin(raw):
            key=s.sha(raw);blobs[key]=raw;return key
        policy=pin(b"fixture rule")
        ev=pin(b"fixture evidence")
        def route(recipe,cpu):
            return dict(recipe_sha256=recipe,decision_sha256=q,
                        cost=dict(cpu_seconds=cpu,gpu_seconds=0,storage_bytes=100,provider_calls=0))
        routes={"mix_cpu":[route(h,10),route(alt,20)]}
        args=dict(read_blob=blobs.get,qualify=lambda *a:True)
        clock=dict(sample_rate_hz=16000,frame_count=32000,source_channels=1)
        envelope=s.freeze(data,anchor,policy,clock,routes,**args)
        eid=s.sha(envelope)
        scope=dict(track="mix",start_frame=0,end_frame=32000)
        def choose(prior,head,recipe,scope=scope,evidence=None,**extra):
            kw=dict(args,verify_head=lambda a,b:True,verify_choice=lambda r:True)
            kw.update(extra)
            return s.select(envelope,eid,data,anchor,prior,head,"mix_cpu",recipe,
                            scope,[ev] if evidence is None else evidence,**kw)
        first=choose([],None,h)
        second=choose([first],s.sha(first),alt,dict(scope,start_frame=1000,end_frame=2000))
        self.assertEqual(json.loads(second)["ordinal"],2)
        self.assertEqual(json.loads(second)["previous_sha256"],s.sha(first))
        with self.assertRaisesRegex(ValueError,"supplement bound"):
            choose([first,second],s.sha(second),h)
        with self.assertRaisesRegex(ValueError,"choice head mismatch"):
            choose([],s.sha(first),alt)
        with self.assertRaisesRegex(ValueError,"current choice head"):
            choose([],None,h,verify_head=lambda *a:False)
        with self.assertRaisesRegex(ValueError,"choice evidence authority"):
            choose([],None,alt,verify_choice=lambda r:False)
        with self.assertRaisesRegex(ValueError,"unlisted recipe"):
            choose([],None,"9"*64)
        with self.assertRaisesRegex(ValueError,"frame bounds"):
            choose([],None,h,dict(scope,end_frame=32001))
        with self.assertRaisesRegex(ValueError,"choice evidence pin"):
            choose([],None,h,evidence=["0"*64])
        with self.assertRaisesRegex(ValueError,"duplicate supplement"):
            choose([first],s.sha(first),h)
        bad_routes={"mix_cpu":[route(h,20),route(alt,20)]}
        bad=s.freeze(data,anchor,policy,clock,bad_routes,**args)
        bid=s.sha(bad)
        def reserve(prior,head,recipe):
            return s.select(bad,bid,data,anchor,prior,head,"mix_cpu",recipe,scope,[ev],
                     **args,verify_head=lambda *a:True,verify_choice=lambda r:True)
        prior=reserve([],None,h)
        with self.assertRaisesRegex(ValueError,"aggregate strategy budget"):
            reserve([prior],s.sha(prior),alt)
        with self.assertRaisesRegex(ValueError,"unqualified route"):
            s.freeze(data,anchor,policy,clock,routes,read_blob=blobs.get,qualify=lambda *a:False)

if __name__=="__main__":
    unittest.main()
