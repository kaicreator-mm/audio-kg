"""Finite actual CPU witnesses, generated-only; no real route authority."""
import copy
import struct
import unittest
from . import r48_protection as p


class ProtectionTests(unittest.TestCase):
    def setUp(self):
        self.raw,self.s=p.fixture()
        self.n=self.s["frames"]
        self.b1=dict(role="B01",source=self.s,coverage=[[0,2400]],eligible=[[100,2200]],
                     protected=[dict(range=[300,400],reason="alignment_conflict")],unknown=[[2100,2200]])
        self.b2=dict(role="B02",source=self.s,coverage=[[0,2000]],eligible=[[100,2000]],
                     protected=[dict(range=[500,600],reason="lexical_tone")],unknown=[[900,950]])
        self.rebind()
    def rebind(self):
        self.h1,self.h2=p.seal(self.b1),p.seal(self.b2)
        self.map=p.reconcile(self.s,self.b1,self.b2,b01_pin=self.h1,b02_pin=self.h2)
    def stage(self,route="FIXTURE_LOCAL_GAIN",target=None,gain=.8):
        return dict(route=route,input_clock=self.s["clock_id"],output_clock=self.s["clock_id"],
                    target=target or [1000,1200],gain=gain,time_map=[[0,0],[2400,2400]])
    def recipe(self,*stages):
        return dict(scope=p.FIXTURE_SCOPE,source=self.s,map_sha256=self.map["map_sha256"],
                    stages=list(stages) or [self.stage()],budget=dict(candidates=1,max_seconds=5,max_frames=2400,gpu_bytes=0),
                    rollback="ORIGINAL_IMMUTABLE")
    def plan(self,r):
        return p.dry_run(r,p.seal(r),self.s,self.b1,self.b2,b01_pin=self.h1,b02_pin=self.h2)
    def run_recipe(self,r,**kwargs):
        return p._execute_fixture(r,p.seal(r),self.b1,self.b2,b01_pin=self.h1,b02_pin=self.h2,**kwargs)
    def test_reconciliation_union_intersection(self):
        self.assertEqual(self.map["protected"],[[300,400],[500,600],[900,950],[2000,2400]])
        self.assertEqual(self.map["editable"],[[100,300],[400,500],[600,900],[950,2000]])
    def test_safe_actual_edit(self):
        r=self.recipe(self.stage())
        q=self.plan(r)
        self.assertEqual(q["state"],"READY_GENERATED_FIXTURE")
        self.assertEqual(q["stages"][0]["footprint"],[992,1208])
        z,w=self.run_recipe(r)
        self.assertEqual(w["state"],"RENDERED_GENERATED_IN_MEMORY")
        self.assertNotEqual(z,self.raw)
        self.assertTrue(p._same_outside(self.raw,z,((992,1208),),2400,2))
        self.assertFalse(w["execution_authority"])
    def test_window_spill_into_protection_and_unknown(self):
        for target in ([402,480],[952,990],[1950,1996]):
            with self.subTest(target=target):
                r=self.recipe(self.stage(target=target))
                self.assertEqual(self.plan(r)["reason"],"FOOTPRINT_PROTECTED_OR_UNKNOWN")
                self.assertEqual(self.run_recipe(r)[0],self.raw)
    def test_stale_and_mismatched_binding(self):
        r=self.recipe()
        r["map_sha256"]="0"*64
        self.assertEqual(self.plan(r)["reason"],"STALE_MAP")
        bad=copy.deepcopy(self.b1);bad["source"]=dict(self.s,stream="a:1")
        with self.assertRaisesRegex(ValueError,"EVIDENCE_BINDING"):
            p.reconcile(self.s,bad,self.b2,b01_pin=p.seal(bad),b02_pin=self.h2)
        with self.assertRaisesRegex(ValueError,"STALE_EVIDENCE"):
            p.reconcile(self.s,self.b1,self.b2,b01_pin="0"*64,b02_pin=self.h2)
    def test_map_and_sequence_conflict(self):
        r=self.recipe(self.stage(),self.stage(target=[1300,1500]))
        r["stages"][1]["input_clock"]="x"
        self.assertEqual(self.plan(r)["reason"],"STAGE_CLOCK_CONFLICT")
        r=self.recipe(self.stage(),self.stage(target=[1300,1500]))
        r["stages"][1]["time_map"]=[[0,0],[1200,1300],[2400,2400]]
        self.assertEqual(self.plan(r)["reason"],"TIME_MAP_ROUTE_UNQUALIFIED")
        r["stages"][1]["time_map"]=[[0,0],[1200,1300],[1100,1400],[2400,2400]]
        self.assertEqual(self.plan(r)["reason"],"TIME_MAP_MONOTONIC")
    def test_conservative_time_projection(self):
        a=[[0,0],[10,13],[20,20]]
        self.assertEqual(p.project_interval((1,3),a),(1,4))
        self.assertEqual(p.project_interval((1,4),a,inverse=True),(0,4))
    def test_injected_local_violation_rollback(self):
        def inject(i,raw):
            if i!=1:return raw
            z=bytearray(raw);struct.pack_into("<f",z,510*8,0.123);return bytes(z)
        r=self.recipe(self.stage(),self.stage(target=[1300,1500]))
        z,w=self.run_recipe(r,_inject=inject)
        self.assertEqual(z,self.raw)
        self.assertEqual(w["reason"],"LOCALIZED_PROTECTION")
        self.assertFalse(w["candidate_published"])
    def test_two_stage_and_linked_scalar_witness(self):
        r=self.recipe(self.stage(),self.stage(target=[1300,1500]),
                      self.stage(route="FIXTURE_LINKED_GAIN",target=[0,2400],gain=.9))
        z,w=self.run_recipe(r)
        self.assertEqual(w["state"],"RENDERED_GENERATED_IN_MEMORY")
        self.assertEqual(len(w["witnesses"]),3)
        baseline=p._scaled(self.raw,2400,2,(0,2400),.9)
        self.assertTrue(p._same_outside(baseline,z,((992,1208),(1292,1508)),2400,2))
        self.assertNotEqual(baseline,z)
    def test_scalar_invariant_violation(self):
        def inject(i,z):
            a=bytearray(z);struct.pack_into("<f",a,100,0.123);return bytes(a)
        z,w=self.run_recipe(self.recipe(self.stage(route="FIXTURE_LINKED_GAIN",target=[0,2400])),_inject=inject)
        self.assertEqual(z,self.raw);self.assertEqual(w["reason"],"SCALAR_INVARIANT")
    def test_cancel_rolls_back_composition(self):
        calls=[0]
        def cancel():
            calls[0]+=1
            return calls[0]>1
        z,w=self.run_recipe(self.recipe(self.stage(),self.stage(target=[1300,1500])),cancel=cancel)
        self.assertEqual(z,self.raw);self.assertEqual(w["reason"],"CANCELLED")
    def test_real_historical_route_never_admitted(self):
        r=self.recipe(self.stage(route="E08_LINKED_UNIFORM_GAIN",target=[0,2400]))
        self.assertEqual(self.plan(r)["reason"],"ROUTE_NOT_QUALIFIED_G2")
        r=self.recipe();r["scope"]="PRIVATE_REAL_SOURCE"
        self.assertEqual(self.plan(r)["reason"],"REAL_ROUTE_NOT_ADMITTED")
    def test_forged_generated_scope_refused(self):
        source=dict(self.s,source_sha256="a"*64)
        source["clock_id"]=p.seal({k:v for k,v in source.items() if k!="clock_id"})
        a=dict(self.b1,source=source);b=dict(self.b2,source=source)
        h1,h2=p.seal(a),p.seal(b)
        m=p.reconcile(source,a,b,b01_pin=h1,b02_pin=h2)
        r=self.recipe();r.update(source=source,map_sha256=m["map_sha256"])
        for row in r["stages"]:
            row["input_clock"]=row["output_clock"]=source["clock_id"]
        q=p.dry_run(r,p.seal(r),source,a,b,b01_pin=h1,b02_pin=h2)
        self.assertEqual(q["reason"],"FIXTURE_SOURCE_PIN")
    def test_callback_exception_rolls_back(self):
        def fail():raise RuntimeError("test callback")
        z,w=self.run_recipe(self.recipe(),cancel=fail)
        self.assertEqual(z,self.raw)
        self.assertEqual(w["reason"],"CALLBACK_OR_BACKEND_ERROR")
        self.assertFalse(w["candidate_published"])
    def test_missing_coverage_and_budget(self):
        self.b1["eligible"]=[[0,2400]];self.b1["coverage"]=[[0,100]]
        with self.assertRaisesRegex(ValueError,"ELIGIBILITY_WITHOUT_COVERAGE"):
            self.rebind()
        self.setUp();r=self.recipe();r["budget"]["gpu_bytes"]=1
        self.assertEqual(self.plan(r)["reason"],"BUDGET")


if __name__=="__main__":
    unittest.main()
