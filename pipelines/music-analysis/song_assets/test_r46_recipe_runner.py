import json, pathlib, subprocess, sys, tempfile, unittest
import numpy as np
from .r46_recipe_runner import BASE,sha,seal,preflight

def fixture():
    t=np.arange(48000)/48000
    f=220*2**((25+15*np.sin(2*np.pi*5*t))/1200)
    x=(.3*np.cos(2*np.pi*np.cumsum(f)/48000)).astype("<f4").tobytes()
    h=sha(x)
    r=dict(scope="GENERATED_ONLY",source=dict(sha256=h,pcm_sha256=h,clock_id="fixture-native",rate=48000,channels=1,frames=48000,role="target",rights="OPERATOR_GENERATED_FIXTURE_ONLY"),
           route="E03_FRACTIONAL_PSOLA",intent="LOCAL_PITCH_CENTER",parameters=dict(start=4800,stop=43200,target_hz=220,strength=1.),
           editable=[[4800,43200]],protected=[[0,4800],[43200,48000]],budget=dict(candidates=1,max_seconds=30),control=h,rollback="ORIGINAL_IMMUTABLE",base=BASE)
    return x,r

class RunnerTests(unittest.TestCase):
    def cli(self,r,x,mode="generated",grant=True,pin=None):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);s=p/"source.f32";s.write_bytes(x);j=p/"recipe.json";j.write_text(json.dumps(r))
            g=p/"grant.json";g.write_text(json.dumps(dict(scope="OPERATOR_GENERATED_FIXTURE_ONLY",recipe_sha256=seal(r),route=r["route"])))
            cmd=[sys.executable,"-m","song_assets.r46_recipe_runner",mode,"--recipe",str(j),"--recipe-sha256",pin or seal(r),"--source",str(s)]
            if grant:cmd+=["--grant",str(g)]
            out=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
            self.assertEqual(s.read_bytes(),x);self.assertEqual(set(v.name for v in p.iterdir()),{"source.f32","recipe.json","grant.json"})
            self.assertFalse(out.stderr,out.stderr)
            return out.returncode,json.loads(out.stdout)
    def test_actual_cli(self):
        x,r=fixture();code,q=self.cli(r,x)
        self.assertEqual(code,0,q);self.assertEqual(q["state"],"RENDERED_GENERATED_IN_MEMORY")
        self.assertNotEqual(q["source_sha256"],q["output_sha256"]);self.assertEqual(q["frames"],48000)
        self.assertEqual(q["backend"]["primary_guard"]["state"],"PASS")
        print("actual_cli",q["backend"]["primary"]["shift_cents"],q["backend"]["primary_guard"]["peak4x"],q["output_sha256"])
    def test_plan(self):
        x,r=fixture();self.assertEqual(self.cli(r,x,mode="plan")[1]["state"],"READY_GENERATED")
    def test_missing_grant(self):
        x,r=fixture();self.assertEqual(self.cli(r,x,grant=False)[1]["reason"],"EXTERNAL_GRANT")
    def test_bad_pin(self):
        x,r=fixture();self.assertEqual(self.cli(r,x,pin="0"*64)[1]["reason"],"RECIPE_PIN")
    def test_source_drift(self):
        x,r=fixture();self.assertEqual(self.cli(r,x+b"bad")[1]["reason"],"SOURCE_PIN")
    def test_protection(self):
        x,r=fixture();r["protected"]=[[20000,21000]];self.assertEqual(self.cli(r,x)[1]["reason"],"PROTECTION_OVERLAP")
    def test_budget(self):
        x,r=fixture();r["budget"]["candidates"]=2;self.assertEqual(self.cli(r,x)[1]["reason"],"BUDGET")
    def test_real_scope(self):
        x,r=fixture();r["scope"]="PRIVATE_REAL_SOURCE_READ_ONLY";r["source"]["rights"]="PRIVATE_OBSERVATION_ONLY";r["editable"]=[];r["protected"]=[[0,48000]]
        code,q=self.cli(r,x);self.assertEqual(code,2);self.assertEqual(q["reason"],"REAL_ROUTE_NOT_ADMITTED")
        self.assertIn("NO_EDITABLE_SUPPORT",q["blockers"])
    def test_wrong_route(self):
        x,r=fixture();r["route"]="unknown";self.assertEqual(self.cli(r,x)[1]["reason"],"ROUTE")
if __name__=="__main__":unittest.main()
