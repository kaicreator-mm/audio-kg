import hashlib
import unittest
import pipeline_v2_qualification as q
import sap_v2_contract as c

class Qualification(unittest.TestCase):
    def test_research_and_adapted_decision_are_distinct(self):
        blobs={}
        def put(obj):
            raw=c.canonical(obj); h=hashlib.sha256(raw).hexdigest();blobs[h]=raw;return h
        base=put(dict(format=q.BASE_SELECTION,task="R02",
                      status="SCOPED_RESEARCH_SELECTION_NOT_PRODUCTION_ADMISSION",
                      acceptedClaims=0,cards=[dict(id="R02-03",roles=["chords"],
                                                 acceptance="fixture",adapt_at="P04")]))
        supplement=put(dict(task="R02A",status="SCOPED_RESEARCH_SELECTION"))
        pins={"R02":base,"R02A":supplement}
        ev=put(dict(fixture="not actual musical evidence"))
        recipe="1"*64
        row=dict(format=q.ADAPTED_DECISION,stage="mix_cpu",recipe_sha256=recipe,
                 selection_sha256=pins,scope="PRODUCTION",evidence_sha256=[ev])
        h=put(row)
        authorize=lambda stage,r,d,raw,selected: d==h and selected["R02A"][0]==supplement
        resolve=q.resolver({"mix_cpu":pins},blobs.get,authorize)
        self.assertTrue(resolve("mix_cpu",recipe,h))
        with self.assertRaisesRegex(ValueError,"research selection"):
            resolve("mix_cpu",recipe,base)
        with self.assertRaisesRegex(ValueError,"adapted decision binding"):
            resolve("mix_cpu","2"*64,h)
        with self.assertRaisesRegex(ValueError,"selection coverage"):
            q.resolver({"mix_cpu":{"R02":base}},blobs.get,authorize)("mix_cpu",recipe,h)
        self.assertFalse(q.resolver({"mix_cpu":pins},blobs.get,lambda *a:False)("mix_cpu",recipe,h))
        blobs[ev]=b"changed"
        with self.assertRaisesRegex(ValueError,"evidence byte pin"):
            resolve("mix_cpu",recipe,h)
        with self.assertRaisesRegex(ValueError,"qualification authority"):
            q.resolver({"mix_cpu":pins},blobs.get,None)

if __name__=="__main__":
    unittest.main()
