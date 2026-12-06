import unittest,json
import s04_late_successor as late
import sap_v2_contract as c
class Late(unittest.TestCase):
    def plan(self):
        return dict(format="audio-kg-p08-normalization-plan/2",acceptedClaims=0,observations=[dict(id="t",role="beats"),dict(id="r",role="review"),dict(id="a",role="adaptation")],
            historical_text=dict(review_id="r",adaptation_id="a",map_sha256="a"*64),selected={"beats":["t"]},numeric=[],preseal=None)
    def test_exact_delta(self):
        p=self.plan();q=json.loads(late.technical_plan(c.canonical(p)))
        self.assertEqual(q,dict(p,observations=p["observations"][:1],historical_text=None))
        self.assertIsNotNone(p["historical_text"])
    def test_selected_protected(self):
        for key in ("numeric","selected","preseal"):
            p=self.plan()
            if key=="numeric":p[key]=["r"]
            elif key=="selected":p[key]["review"]=["r"]
            else:p[key]=dict(supplied={"orig":dict(observation_id="r")},later={})
            with self.assertRaises(ValueError):late.technical_plan(c.canonical(p))
    def test_missing_and_wrong_identity(self):
        p=self.plan();p["historical_text"]=None
        with self.assertRaises(ValueError):late.technical_plan(c.canonical(p))
        p=self.plan();p["historical_text"]["review_id"]="t"
        with self.assertRaises(ValueError):late.technical_plan(c.canonical(p))
if __name__=="__main__":unittest.main()
