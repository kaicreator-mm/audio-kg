import unittest
import k01_song_knowledge as k
from knowledge_consumption import runtime
class Knowledge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.bundle=runtime.load()
    def test_pinned_overlay(self):
        self.assertEqual(self.bundle["sha256"],runtime.OVERLAY_SHA)
        self.assertEqual(len(self.bundle["claims"]),44)
    def test_advisory_dependency_closure(self):
        for kind in k.POLICY:
            rows=k.advisory(self.bundle,kind);refs={x["claim_ref"] for x in rows}
            for x in rows:
                self.assertIn(x["claim_ref"],self.bundle["claims"])
                self.assertEqual(x["state"],"INSUFFICIENT_EVIDENCE")
                self.assertTrue(set(x["requires"])<=refs)
                self.assertTrue(x["condition"])
        self.assertTrue(k.advisory(self.bundle,"decoded_peak"))
    def test_unknown_policy_denied(self):
        with self.assertRaises(KeyError):k.advisory(self.bundle,"invented_rule")
if __name__=="__main__":unittest.main()
