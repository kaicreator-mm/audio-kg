import unittest,copy
from v02_r2_reference_protocol import *
class Protocol(unittest.TestCase):
    def fixture(self,metric="chord",groups=6):
        scopes=[];refs={};pred={}
        for g in range(groups):
            h=("%064x"%(g+1))
            for w in range(2):
                k=f"{g}-{w}";lo=w*20000;hi=lo+20000
                s={"id":k,"source":h,"group":f"g{g}","rate":1000,"frames":40000,"lo":lo,"hi":hi,
                    "split":"dev","exposure":"CLEARED_FOR_SPLIT","B5":False}
                values=[{"start_frame":lo,"end_frame":hi,"label":[0,"maj"]}] if metric=="chord" else list(range(lo,hi,1000))
                ref={"format":"audio-kg-r2-native-reference/1","window_id":k,"source":h,"lo":lo,"hi":hi,"rate":1000,"metric":metric,"values":values}
                refs[k]=canonical(ref);s["reference_sha256"]=sha(refs[k]);scopes.append(s)
                abstain=[{"start_frame":lo,"end_frame":hi,"label":None}] if metric=="chord" else []
                pred[k]={}
                for name,v in (("base",abstain),("challenger",values)):
                    pred[k][name]={"source":h,"lo":lo,"hi":hi,"rate":1000,"route":name,"recipe_sha256":sha(name.encode()),"state":"TERMINAL_CANDIDATE","values":v,"artifact_sha256":sha(canonical(v))}
        p={"format":"audio-kg-r2-paired-score-plan/1","split":"dev","metric":metric,"protocol_sha256":sha(canonical(protocol())),
            "routes":["base","challenger"],"route_pins":{k:sha(k.encode()) for k in ("base","challenger")},"scopes":scopes}
        return p,refs,pred
    def args(self,p,refs,pred,changes=None):
        raw=canonical(p);ph=sha(raw)
        r={"format":"audio-kg-r2-independent-reference-permission/1","plan_sha256":ph,"split":p["split"],"status":"APPROVED_CURRENT",
            "role":"INDEPENDENT_REFERENCE","reference_origin":"INDEPENDENT_HUMAN","frozen_before_candidate_exposure":True,
            "group_isolation_verified":True,"rights":"LAWFUL_PRIVATE_EVALUATION","B5_access":False,
            "authority_ref":"SYNTHETIC_TEST_NOT_AUTHORITY","group_registry_sha256":"a"*64}
        r.update(changes or {});rr=canonical(r)
        return dict(plan_raw=raw,plan_sha=ph,permission_sha=sha(rr),resolve_permission=lambda _:rr,references=refs,predictions=pred)
    def test_method(self):
        p=protocol();self.assertEqual(p["original_corpus"]["denominator"],100)
        self.assertEqual(p["reference_targets"],{"dev":12,"iteration":8,"locked_final":8})
        self.assertEqual(p["actual_reference_labels"],0)
        self.assertFalse(p["dispatch_authorized"])
    def test_chord(self):
        a=evaluate(**self.args(*self.fixture()))
        self.assertEqual(a["sufficiency"],"SUFFICIENT_FOR_SCOPED_COMPARISON_NOT_ACCURACY_PASS")
        self.assertEqual(a["arithmetic"]["routes"]["base"]["abstained_seconds"],240)
        self.assertEqual(a["arithmetic"]["routes"]["challenger"]["correct_seconds"],240)
        self.assertEqual(a["adoption"],"NOT_AUTHORIZED")
    def test_beat(self):
        a=evaluate(**self.args(*self.fixture("beat")))
        self.assertEqual(a["arithmetic"]["routes"]["base"]["missed_events"],240)
        self.assertEqual(a["arithmetic"]["routes"]["challenger"]["matched_events"],240)
        self.assertEqual(a["sufficiency"],"SUFFICIENT_FOR_SCOPED_COMPARISON_NOT_ACCURACY_PASS")
    def test_insufficient(self):
        a=evaluate(**self.args(*self.fixture(groups=5)))
        self.assertEqual(a["independent_accuracy"],"NOT_ASSESSED")
    def test_authority(self):
        for change in ({"reference_origin":"GEMINI"},{"frozen_before_candidate_exposure":False},{"rights":"UNKNOWN"},{"group_isolation_verified":False}):
            with self.assertRaisesRegex(ValueError,"reference authority"):evaluate(**self.args(*self.fixture(),changes=change))
    def test_locked_no_resolver(self):
        p,r,z=self.fixture();p["split"]="locked_final"
        a=self.args(p,r,z)
        def never(_):raise AssertionError("B5 resolver called")
        a["resolve_permission"]=never
        with self.assertRaisesRegex(ValueError,"locked final"):evaluate(**a)
    def test_missing_and_drift(self):
        p,r,z=self.fixture();z.pop("0-0")
        with self.assertRaisesRegex(ValueError,"fixed paired"):evaluate(**self.args(p,r,z))
        p,r,z=self.fixture();z["0-0"]["base"]["source"]="f"*64
        with self.assertRaisesRegex(ValueError,"prediction scope"):evaluate(**self.args(p,r,z))
        p,r,z=self.fixture();r["0-0"]+=b" "
        with self.assertRaisesRegex(ValueError,"receipt pin"):evaluate(**self.args(p,r,z))
    def test_exposure(self):
        p,r,z=self.fixture();p["scopes"][0]["exposure"]="UNKNOWN"
        with self.assertRaisesRegex(ValueError,"exposure"):evaluate(**self.args(p,r,z))
        p,r,z=self.fixture();p["scopes"][0]["group"]="UNKNOWN"
        with self.assertRaisesRegex(ValueError,"native reference"):evaluate(**self.args(p,r,z))
    def test_unassessable_group_not_counted(self):
        p,r,z=self.fixture("beat",groups=6)
        for s in p["scopes"]:
            if s["group"]!="g0":continue
            k=s["id"];x=json.loads(r[k]);x["excluded"]=[[s["lo"],s["hi"]]]
            r[k]=canonical(x);s["reference_sha256"]=sha(r[k])
        a=evaluate(**self.args(p,r,z))
        self.assertEqual(a["arithmetic"]["groups"],6)
        self.assertEqual(a["assessed_groups"],5)
        self.assertGreaterEqual(a["arithmetic"]["routes"]["base"]["reference_events"],120)
        self.assertEqual(a["sufficiency"],"NOT_ASSESSED")
    def test_route_recipe_pin(self):
        p,r,z=self.fixture();z["0-0"]["base"]["recipe_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"prediction scope"):evaluate(**self.args(p,r,z))
