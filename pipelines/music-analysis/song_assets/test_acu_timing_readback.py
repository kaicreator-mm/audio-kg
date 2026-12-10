import copy,json,os,pathlib,unittest
import acu_timing_readback as t
import acu_contract as acu

ROOT=pathlib.Path(os.environ["A03_ROOT"])
def read(p):return (ROOT/p).read_bytes()
def inputs():
    r="docs/architecture/v020/v02/r4/"
    return dict(index_raw=read("docs/architecture/v020/sap-v2/R04-UNIFIED-TECHNICAL-INDEX.json"),
        inventory_raw=read("docs/architecture/v020/v02/r4.1/a01/INVENTORY.json"),
        fragment_raw=read("docs/architecture/v020/v02/r4.1/a03/TIMING-TECHNICAL-FRAGMENT.json"),
        implementation_bytes={p:read(p) for p,_,_ in t.SOURCE.values()},
        evidence_raw={p:read(r+p) for p in t.old.PINS},
        historical_raw=read(r+"R5-CONSUMPTION-DEV-ACTUAL-RESULT.json"))

class Tests(unittest.TestCase):
    def setUp(self):
        self.args=inputs(); self.a=t.Readback(**self.args)
        self.source=next(iter(self.a._rows))
    def test_discovery(self):
        d=self.a.discover()
        self.assertEqual(d["capability"],"vocal.timing.edit")
        self.assertEqual([x["route"] for x in d["candidates"]],["wsola","atempo"])
        self.assertTrue(all(x["state"]=="LIMITED" for x in d["candidates"]))
        self.assertFalse(d["execution_authority"])
        for r in t.SOURCE:acu.descriptor(self.a.describe(r))
    def test_real_eight_receipt_readbacks(self):
        results=[self.a.evaluate(r,s,self.a.request(r,s)) for s in self.a._rows for r in t.SOURCE]
        self.assertEqual(len(results),8)
        self.assertEqual({x["ordinal"] for x in results},{31,41,61,71})
        self.assertEqual(sum(x["paired_frames"] for x in results),408)
        self.assertTrue(all(x["engineering_status"]=="HISTORICAL_PASS" and x["plan"]["state"]=="EVALUATION_ONLY" for x in results))
        self.assertTrue(all(x["quality_status"]=="NOT_ASSESSED" and x["new_run"]=="NOT_RUN" and not x["current_audio_authority"] and x["winner"] is None for x in results))
        print("actual historical receipt rows:",[(x["ordinal"],x["route"],round(x["nominal_rms_reduction"],5)) for x in results])
    def test_no_change(self):
        self.assertEqual(self.a.evaluate()["plan"]["state"],"NO_CHANGE")
    def test_cross_route_and_source(self):
        r=self.a.request("wsola",self.source)
        self.assertNotEqual(self.a.evaluate("atempo",self.source,r)["plan"]["state"],"EVALUATION_ONLY")
        other=next(x for x in self.a._rows if x!=self.source)
        self.assertNotEqual(self.a.evaluate("wsola",other,r)["plan"]["state"],"EVALUATION_ONLY")
    def test_scope_mode_and_budget(self):
        for k,v in [("scope","PRODUCTION"),("mode","PLAN_RENDER"),("authority_ref","other"),("resources",dict(t.BUDGET,gpu_bytes=1))]:
            r=self.a.request("wsola",self.source);r[k]=v
            self.assertNotEqual(self.a.evaluate("wsola",self.source,r)["plan"]["state"],"EVALUATION_ONLY")
    def test_clock_substitution_recomputed(self):
        r=self.a.request("wsola",self.source)
        for h in r["artifacts"].values():
            h["clock"]["sample_rate_hz"]=44100
            h["clock_id"]=acu.clock_id(h["source_sha256"],h["pcm_sha256"],h["clock"])
        self.assertNotEqual(self.a.evaluate("wsola",self.source,r)["plan"]["state"],"EVALUATION_ONLY")
    def test_candidate_target_swap(self):
        r=self.a.request("wsola",self.source);r["artifacts"]["target"]=self.a.request("atempo",self.source)["artifacts"]["target"]
        self.assertNotEqual(self.a.evaluate("wsola",self.source,r)["plan"]["state"],"EVALUATION_ONLY")
    def test_stale_pins(self):
        for k in ["index_raw","inventory_raw","historical_raw"]:
            q=dict(self.args);q[k]+=b" "
            with self.assertRaises(ValueError):t.Readback(**q)
        q=copy.deepcopy(self.args);q["evidence_raw"][t.X48]+=b" "
        with self.assertRaises(ValueError):t.Readback(**q)
        q=copy.deepcopy(self.args);q["implementation_bytes"][t.SOURCE["wsola"][0]]+=b" "
        with self.assertRaises(ValueError):t.Readback(**q)
    def test_fragment_promotion(self):
        q=dict(self.args);f=json.loads(q["fragment_raw"]);f["records"][-1]["state"]="QUALIFIED";q["fragment_raw"]=json.dumps(f).encode()
        with self.assertRaises(ValueError):t.Readback(**q)
    def test_negative_history(self):
        self.assertEqual({x["ordinal"]:x["state"] for x in self.a.negative_history()},
            {1:"INHERITED_ABSTENTION",11:"QUALITY_FAIL",21:"BLOCKED_UPSTREAM_CONTOUR"})

if __name__=="__main__":unittest.main()
