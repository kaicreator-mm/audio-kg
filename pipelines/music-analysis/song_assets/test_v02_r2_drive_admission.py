import copy,unittest
from v02_r2_drive_admission import match_source,check_batch,sha,canonical,PURPOSE,CHANNEL

class Admission(unittest.TestCase):
    def source(self,n=1):
        return {"drive_id":"test-"+str(n),"bytes":100,"sha256":format(n,"064x"),"md5":format(n,"032x")}
    def observed(self,n=1):
        s=self.source(n);return {"id":s["drive_id"],"bytes":s["bytes"],"sha256":s["sha256"],"md5":s["md5"]}
    def plan(self):
        return {"format":"audio-kg-r2-batch-plan/1","batch":"E08","purpose":PURPOSE,"channel":CHANNEL,
                "retention":"PRIVATE_TEST_FIXTURE","cost_policy":"UNKNOWN_EXPLICITLY_ACCEPTED","cost_limit_minor":None,
                "members":[{"ordinal":n,"state":"VALID","source":self.source(n)} if n<=18 else {"ordinal":n,"state":"FAILED_RETAINED"} for n in range(1,21)],
                "canary_ordinals":[1,2,3,4,5],"max_attempts":19,
                "attempts":[{"id":"p"+str(n),"ordinal":n,"role":"primary","round":1} for n in range(1,19)]+[{"id":"s1","ordinal":1,"role":"supplement","round":1}]}
    def check(self,p=None,ledger=None,proposed=None,phase="CANARY",changes=None,obs=None):
        p=self.plan() if p is None else p;raw=canonical(p);h=sha(raw)
        r={"format":"audio-kg-r2-batch-permission/1","plan_sha256":h,"status":"APPROVED_CURRENT",
           "purpose":PURPOSE,"channel":CHANNEL,"authority_ref":"synthetic-fixture-not-authority",
           "retention":p["retention"],"cost_policy":p["cost_policy"],"max_attempts":p["max_attempts"],
           "training":False,"publication":False,"canonical_import":False}
        if p["cost_policy"]=="FIXED_APPROVED_LIMIT":r.update(cost_limit_minor=p["cost_limit_minor"],currency=p["currency"])
        r.update(changes or {});rr=canonical(r)
        return check_batch(raw,plan_sha256=h,approved_permission_sha256=sha(rr),resolve_permission=lambda _:rr,
                           observed_sources={n:self.observed(n) for n in range(1,19)} if obs is None else obs,
                           attempt_ledger=ledger or [],proposed_ids=["p1"] if proposed is None else proposed,phase=phase)
    def test_source(self):
        self.assertEqual(match_source(self.source(),self.observed())["association"],"DRIVE_SHA256_AND_SIZE")
        x=self.observed();x["sha256"]=None
        self.assertEqual(match_source(self.source(),x)["association"],"DRIVE_MD5_SIZE_LOCAL_SHA256_ASSOCIATION")
    def test_wrong_source(self):
        for k,v in (("id","wrong"),("bytes",101),("sha256","f"*64),("md5","f"*32)):
            x=self.observed();x[k]=v
            with self.assertRaises(ValueError):match_source(self.source(),x)
    def test_missing_hash(self):
        x=self.observed();x.update(sha256=None,md5=None)
        with self.assertRaises(ValueError):match_source(self.source(),x)
    def test_valid_canary(self):
        r=self.check();self.assertEqual(r["fixed_denominator"],20);self.assertFalse(r["dispatch_authorized"])
        self.assertEqual(r["remaining_after_proposal"],18)
    def test_permission(self):
        for x in ({"status":"STAGING_ONLY"},{"training":True},{"plan_sha256":"0"*64},{"retention":"other"},{"canonical_import":True}):
            with self.assertRaises(ValueError):self.check(changes=x)
    def test_failed_counts_and_remainder(self):
        p=self.plan();h=sha(canonical(p));a=[{"id":"p"+str(n),"state":"FAILED" if n==1 else "SUCCESS","plan_sha256":h} for n in range(1,6)]
        r=self.check(p,a,["p6"],"REMAINDER")
        self.assertEqual(r["consumed"],5);self.assertEqual(r["remaining_after_proposal"],13)
        with self.assertRaises(ValueError):self.check(p,a,["p1"],"CANARY")
        with self.assertRaises(ValueError):self.check(p,a[:4],["p6"],"REMAINDER")
    def test_wrong_members(self):
        p=self.plan();p["members"].pop()
        with self.assertRaises(ValueError):self.check(p)
        p=self.plan();p["members"][1]["source"]=p["members"][0]["source"]
        with self.assertRaises(ValueError):self.check(p)
    def test_attempt_limits(self):
        for ids in (["p1","p1"],["p19"],["p6"]):
            with self.assertRaises(ValueError):self.check(proposed=ids)
        p=self.plan();p["attempts"].append({"id":"extra","ordinal":1,"role":"supplement","round":1});p["max_attempts"]=20
        with self.assertRaises(ValueError):self.check(p)
        p=self.plan();p["max_attempts"]=18
        with self.assertRaises(ValueError):self.check(p)
    def test_source_readback(self):
        with self.assertRaises(ValueError):self.check(obs={})
    def test_wrong_cost(self):
        p=self.plan();p["cost_limit_minor"]=0
        with self.assertRaises(ValueError):self.check(p)
    def test_fixed_cost(self):
        p=self.plan();p.update(cost_policy="FIXED_APPROVED_LIMIT",currency="USD",cost_limit_minor=19)
        for a in p["attempts"]:a["reserved_cost_minor"]=1
        self.assertEqual(self.check(p)["spent_or_reserved_cost_minor"],0)
        h=sha(canonical(p));l=[{"id":"p1","state":"FAILED","plan_sha256":h,"actual_cost_minor":1}]
        self.assertEqual(self.check(p,l,["p2"])["spent_or_reserved_cost_minor"],1)
        l[0]["actual_cost_minor"]=2
        with self.assertRaises(ValueError):self.check(p,l,["p2"])
        p["cost_limit_minor"]=18
        with self.assertRaises(ValueError):self.check(p)
    def test_unfinished_canary_and_missing_primary(self):
        p=self.plan();h=sha(canonical(p))
        l=[{"id":"p"+str(n),"state":"IN_FLIGHT" if n==5 else "SUCCESS","plan_sha256":h} for n in range(1,6)]
        with self.assertRaises(ValueError):self.check(p,l,["p6"],"REMAINDER")
        p["attempts"].pop(4)
        with self.assertRaises(ValueError):self.check(p)
