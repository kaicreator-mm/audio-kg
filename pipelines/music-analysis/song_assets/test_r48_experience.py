import unittest,copy,os
from . import r48_experience as e

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m,cls.b,cls.s=e.load(os.environ["R48_ROOT"])
    def test_history(self):
        self.assertEqual(len(self.b["nodes"]),168)
        self.assertEqual(len(self.m["attempts"]),18)
        self.assertEqual(len(self.s["reviewed_local_supplements"]),6)
        self.assertEqual(sum(x["evidence"]["asset"]=="receipt" for x in self.m["attempts"]),12)
    def test_advice_missing(self):
        q=e.query(self.m,self.b,self.s,"composition.protection",{})
        self.assertEqual(q["rules"][0]["context"],"MISSING")
        self.assertFalse(q["execution_authority"])
    def test_advice_contradiction(self):
        q=e.query(self.m,self.b,self.s,"vocal.timing.edit",{"verified_anchors":False})
        self.assertEqual(q["rules"][0]["context"],"CONTRADICTED")
        self.assertTrue(any(x["result"]=="FAILED" for x in q["attempts"]))
    def test_complete_not_qualified(self):
        q=e.query(self.m,self.b,self.s,"mix.headroom",dict(native_clock=True,source_rights=True,current_route_grant=True,verified_headroom=True))
        self.assertTrue(all(r["context"]=="CONTEXT_PRESENT_NOT_QUALIFIED" for r in q["rules"]))
        self.assertFalse(q["automatic_selection"])
    def test_legacy_negative(self):
        q=e.query(self.m,self.b,self.s,"vocal.timing.edit",{},"p03.fixed_ola_stretch")
        self.assertEqual(q["legacy"][0]["disposition"],"NEGATIVE_BASELINE")
    def test_unknown(self):
        self.assertEqual(e.query(self.m,self.b,self.s,"unknown",{})["rules"],[])
        with self.assertRaises(ValueError):e.query(self.m,self.b,self.s,"unknown",{"x":None})
    def event(self):
        return dict(slot="R48-DEV-01-R",route="C00_PROTECTION",source_sha256="1"*64,implementation_sha256="2"*64,recipe_sha256="3"*64,receipt_sha256="4"*64,version="a"*40,parameters=None,cost_seconds=None,result="HOLD",negative="synthetic schema witness",scope="DEV_UNREVIEWED")
    def test_feedback_dedupe(self):
        v=self.event();q=e.preview([v,copy.deepcopy(v)])
        self.assertEqual(len(q["events"]),1);self.assertEqual(q["state"],"PENDING_REVIEW_NOT_INGESTED")
        self.assertFalse(q["execution_authority"])
    def test_feedback_conflict(self):
        v=self.event();w=dict(v,negative="changed")
        with self.assertRaisesRegex(ValueError,"FEEDBACK_CONFLICT"):e.preview([v,w])
    def test_feedback_reject(self):
        v=self.event()
        for patch in (dict(slot="HOLDOUT"),dict(source_sha256="fake"),dict(negative=None),dict(scope="FORMAL"),dict(cost_seconds=-1)):
            with self.subTest(patch=patch),self.assertRaises(ValueError):e.preview([dict(v,**patch)])
    def test_missing_slot_unknowns(self):
        v=dict(self.event(),route="UNSELECTED",source_sha256=None,implementation_sha256=None,recipe_sha256=None,negative="missing admitted human source")
        q=e.preview([v])
        self.assertIsNone(q["events"][0]["event"]["source_sha256"])
        for patch in (dict(result="RENDERED"),dict(result="NO_CHANGE"),dict(receipt_sha256=None)):
            with self.subTest(patch=patch),self.assertRaises(ValueError):e.preview([dict(v,**patch)])
