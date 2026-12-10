"""A02 deterministic contract fixtures; no audio, model or runtime admission."""
import copy
import unittest
import acu_contract as c

H = "a"*64
Q = "b"*64
T = "c"*64
CLOCK = dict(sample_rate_hz=48000, frame_count=48000, source_channels=1)
BUDGET = dict(cpu_threads=2, gpu_bytes=0, memory_bytes=10000, disk_bytes=1000, timeout_seconds=10)


def handle(role, kind):
    return dict(role=role, kind=kind, artifact_sha256={"source":H,"reference":Q,"target":T}[role],
                source_sha256=H, pcm_sha256=Q, clock=copy.deepcopy(CLOCK),
                clock_id=c.clock_id(H,Q,CLOCK), start_frame=0, end_frame=48000,
                lineage_sha256=T, authority_ref="fixture:rights")


def fixture():
    d = dict(format=c.FORMAT, capability_id="vocal.timing.edit", contract_version="0.1.0",
             implementation_id="timing.wsola", implementation_version="0.1.0",
             implementation_pin=H, registry_sha256=Q, qualification_ref="fixture:qualification",
             qualification_state="QUALIFIED", problem="Timing edit", when="explicit target", not_when="unknown clock",
             input_roles=["source","reference","target"], output_kind="audio",
             parameters={"ratio":dict(unit="ratio", minimum=.8, maximum=1.2, default=1.0)},
             applicability_refs=["fixture:applicability"], license_ref="fixture:license",
             requirements_ref="fixture:requirements", evidence_refs=["fixture:evidence"],
             experience_refs=["fixture:experience"], latency_policy="MEASURED", clock_policy="EXPLICIT_MAP",
             budget_limits=copy.deepcopy(BUDGET), bypass_policy="NO_CHANGE")
    r = dict(descriptor_sha256=c.descriptor(d), implementation_pin=H, registry_sha256=Q, route="timing.wsola",
             mode="PLAN_RENDER", scope="PRIVATE_DEV", artifacts={"source":handle("source","audio"),
             "reference":handle("reference","audio"),"target":handle("target","control")},
             parameters={"ratio":dict(unit="ratio",value=1.1)}, evidence_refs=["fixture:evidence"],
             authority_ref="fixture:rights", resources=copy.deepcopy(BUDGET))
    return d,r


def yes(*args): return True


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.d,self.r=fixture()
        self.resolvers=dict(verify_registry=yes,verify_artifact=yes,verify_evidence=yes,
                            check_applicability=yes,authorize=yes)

    def plan(self, state, **kw):
        x=c.plan(self.d,self.r,**(self.resolvers|kw))
        self.assertEqual(x["state"],state)
        self.assertFalse(x["execution_authority"])
        self.assertFalse(x["publication"])
        self.assertFalse(x["production_adoption"])
        self.assertEqual((x["run_status"],x["quality_status"]),("NOT_RUN","NOT_ASSESSED"))
        return x

    def test_default(self):
        self.assertEqual(c.plan(None)["state"],"NO_CHANGE")

    def test_ready_plan_and_evaluation(self):
        self.assertEqual(self.plan("READY")["plan_sha256"],c.digest(self.r))
        self.r["mode"]="EVALUATION_ONLY"
        self.plan("EVALUATION_ONLY")

    def test_limited_cannot_render(self):
        for q in ("LIMITED","DISCOVERED"):
            with self.subTest(q=q):
                self.d["qualification_state"]=q
                self.r["descriptor_sha256"]=c.descriptor(self.d)
                self.r["mode"]="PLAN_RENDER"
                self.plan("BLOCKED")
                self.r["mode"]="EVALUATION_ONLY"
                self.plan("EVALUATION_ONLY")

    def test_each_resolver_required_and_literal_true(self):
        def boom(*a): raise RuntimeError("fixture")
        for k in self.resolvers:
            for f in (None,lambda *a:1,lambda *a:False,boom):
                with self.subTest(k=k,f=f):
                    self.plan("BLOCKED",**{k:f})

    def test_resolver_gets_copy(self):
        def mutate(d,r): r["route"]="wrong"; d["implementation_pin"]="wrong"; return True
        x=self.plan("READY",authorize=mutate)
        self.assertEqual(x["plan_sha256"],c.digest(self.r))

    def test_stale_contract_and_route(self):
        for k,v in (("descriptor_sha256",T),("implementation_pin",T),("registry_sha256",T),
                    ("route","timing.atempo"),("mode","EXECUTE"),("evidence_refs",["wrong"])):
            with self.subTest(k=k):
                self.d,self.r=fixture();self.r[k]=v;self.plan("REJECTED")

    def test_typed_roles(self):
        for role,k,v in (("source","role","reference"),("reference","kind","control"),
                         ("target","kind","audio"),("source","pcm_sha256",T)):
            with self.subTest(role=role,k=k):
                self.d,self.r=fixture();self.r["artifacts"][role][k]=v;self.plan("REJECTED")
        self.d,self.r=fixture();del self.r["artifacts"]["target"];self.plan("REJECTED")

    def test_geometry_and_target_binding(self):
        for k,v in (("sample_rate_hz",44100),("frame_count",True),("source_channels",0)):
            with self.subTest(k=k):
                self.d,self.r=fixture();self.r["artifacts"]["source"]["clock"][k]=v;self.plan("REJECTED")
        for k,v in (("start_frame",-1),("end_frame",48001),("end_frame",None)):
            with self.subTest(k=k):
                self.d,self.r=fixture();self.r["artifacts"]["target"][k]=v;self.plan("REJECTED")
        self.d,self.r=fixture();t=self.r["artifacts"]["target"]
        t["source_sha256"]=T;t["clock_id"]=c.clock_id(T,Q,CLOCK);self.plan("REJECTED")
        self.d,self.r=fixture();self.r["artifacts"]["source"]["end_frame"]=100;self.plan("REJECTED")

    def test_units_finite_range(self):
        for v in (True,float("nan"),float("inf"),1.21,.79,"1"):
            with self.subTest(v=v):
                self.d,self.r=fixture();self.r["parameters"]["ratio"]["value"]=v;self.plan("REJECTED")
        self.d,self.r=fixture();self.r["parameters"]["ratio"]["unit"]="seconds";self.plan("REJECTED")
        self.d,self.r=fixture();self.r["parameters"]["extra"]={};self.plan("REJECTED")

    def test_budget_and_scope(self):
        for k,v in (("cpu_threads",3),("gpu_bytes",1),("timeout_seconds",0),("disk_bytes",True)):
            with self.subTest(k=k):
                self.d,self.r=fixture();self.r["resources"][k]=v;self.plan("REJECTED")
        self.d,self.r=fixture();self.r["authority_ref"]="";self.plan("REJECTED")
        self.d,self.r=fixture();self.r["scope"]="other"
        self.plan("BLOCKED",authorize=lambda d,r:r["scope"]=="PRIVATE_DEV")

    def test_descriptor_rejects_missing_or_untyped(self):
        for k,v in (("contract_version","v1"),("input_roles",["source","source"]),
                    ("bypass_policy","AUTO"),("parameters",{"ratio":{"unit":"ratio","minimum":0,"maximum":1,"default":True}})):
            with self.subTest(k=k):
                self.d,self.r=fixture();self.d[k]=v;self.plan("REJECTED")

    def test_result_separate_states(self):
        r=dict(plan_sha256=H,run_status="NOT_RUN",quality_status="NOT_ASSESSED",
               run_receipt_sha256=None,quality_receipt_sha256=None)
        self.assertEqual(c.result_contract(r)["quality_status"],"NOT_ASSESSED")
        r.update(run_status="RENDERED",run_receipt_sha256=Q)
        with self.assertRaises(ValueError):c.result_contract(r)
        self.assertEqual(c.result_contract(r,verify_run=yes)["quality_status"],"NOT_ASSESSED")
        for state in ("PASS","FAIL"):
            r.update(quality_status=state,quality_receipt_sha256=T)
            with self.assertRaises(ValueError):c.result_contract(r,verify_run=yes)
            self.assertEqual(c.result_contract(r,verify_run=yes,verify_quality=yes)["quality_status"],state)
        r["run_status"]="FAILED"
        with self.assertRaises(ValueError):c.result_contract(r,verify_run=yes,verify_quality=yes)


if __name__=="__main__":unittest.main()
