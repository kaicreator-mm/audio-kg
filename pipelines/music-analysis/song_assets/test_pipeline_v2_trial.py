import hashlib
import pathlib
import tempfile
import unittest
import pipeline_v2_trial as t
import pipeline_v2_intent as p
import sap_v2_contract as c

class Trial(unittest.TestCase):
    def test_actual_source_and_trial_only(self):
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/"source.raw"
            path.write_bytes(b"synthetic qualification source")
            h=hashlib.sha256(path.read_bytes()).hexdigest()
            source=p.source_identity(path,h,"fixture",{})
            blobs={}
            def put(obj):
                raw=c.canonical(obj)
                sha=hashlib.sha256(raw).hexdigest()
                blobs[sha]=raw
                return sha
            recipe=put({"recipe":"fixture"})
            authority=put({"scope":"fixture only"})
            budget=dict(wall_seconds=10,host_bytes=10000,gpu_bytes=0,output_bytes=1000,provider_calls=0)
            card=put(dict(format="audio-kg-trial-card/1",task="R02A",stage="mix_cpu",recipe_sha256=recipe,
                          source_sha256=h,budget=budget,metrics=["fixture score"],decision_rule="fixture"))
            args=dict(read_blob=blobs.get,admit=lambda raw:True)
            raw=t.freeze(path,source,"mix_cpu",recipe,card,authority,budget,**args)
            anchor=hashlib.sha256(raw).hexdigest()
            self.assertEqual(t.authorize(raw,anchor,path,**args)["stage"],"mix_cpu")
            with self.assertRaisesRegex(ValueError,"intent bytes"):
                p.load_intent(raw)
            with self.assertRaisesRegex(ValueError,"trial not admitted"):
                t.authorize(raw,anchor,path,read_blob=blobs.get,admit=lambda raw:False)
            with self.assertRaisesRegex(ValueError,"trial card binding"):
                t.freeze(path,source,"mix_cpu",recipe,card,authority,dict(budget,wall_seconds=20),**args)
            with self.assertRaisesRegex(ValueError,"trial budget"):
                t.freeze(path,source,"mix_cpu",recipe,card,authority,dict(budget,provider_calls=1),**args)
            with self.assertRaisesRegex(ValueError,"qualification byte pin"):
                t.authorize(raw,"0"*64,path,**args)
            path.write_bytes(b"changed source")
            with self.assertRaisesRegex(ValueError,"source bytes"):
                t.authorize(raw,anchor,path,**args)

if __name__=="__main__":
    unittest.main()
