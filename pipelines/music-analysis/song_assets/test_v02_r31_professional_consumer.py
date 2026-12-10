import unittest,copy
from v02_r31_professional_consumer import augment,sha,canonical,descriptors
import numpy as np
class ProfessionalConsumerTests(unittest.TestCase):
    def setUp(self):
        self.c={"a":{"role":"estimated_vocals","support_centers":[0,10],"metric":"x","value":1,"unit":"Hz","kind":"CANDIDATE"}}
        a={"inventory_sha256":sha(canonical(self.c))};h=sha(canonical(a));self.s={"anchor":a,"request_sha256":h,"cards":self.c,"prompt":"request="+h}
    def test_extension(self):
        q=augment(self.s,{"b":self.c["a"]});self.assertEqual(q["cards"]["a"],self.c["a"]);self.assertNotEqual(q["request_sha256"],self.s["request_sha256"])
        self.assertEqual(q["anchor"]["inventory_sha256"],sha(canonical(q["cards"])))
    def test_collision(self):
        with self.assertRaises(ValueError):augment(self.s,self.c)
    def test_prompt_pin(self):
        self.s["prompt"]="missing"
        with self.assertRaises(ValueError):augment(self.s,{})
    def test_descriptors(self):
        y=np.sin(np.arange(16000)*2*np.pi*220/16000).astype("float32")
        q,n=descriptors(y,{"source":{"role":"estimated_vocals"},"id":"a","regions":[]})
        self.assertEqual(n,1);self.assertTrue(q);self.assertTrue(all(v["support_centers"][1]<len(y) for v in q.values()))
