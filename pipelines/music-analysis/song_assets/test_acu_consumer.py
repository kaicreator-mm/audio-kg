"""E01 exact retained metadata, shared consumer and actual local transports."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import acu_consumer as c
import acu_timing_readback as t
import technical_registry as registry
from test_acu_timing_readback import inputs

ROOT=Path(os.environ["A03_ROOT"])
SCRIPT=Path(c.__file__).resolve()

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args=inputs()
        cls.legacy=t.Readback(**cls.args)
        cls.api=c.load(ROOT)
        cls.source=cls.api.call("describe",{"route":"wsola"})["result"]["historical_sources"][0]["source_sha256"]

    def request(self,route="wsola",source=None):
        s=source or self.source
        d=self.api.call("describe",{"route":route,"source_sha256":s})["result"]
        return dict(route=route,source_sha256=s,request=d["historical_request_template"])

    def cli(self,name,args):
        p=subprocess.run([sys.executable,str(SCRIPT),"--root",str(ROOT),"call",name],
                         input=c.dumps(args),capture_output=True,text=True,timeout=12)
        return p.returncode,json.loads(p.stdout)

    def test_integrated_index(self):
        base=json.loads(self.args["index_raw"])
        ix=self.api._readback._index
        self.assertEqual((len(base["records"]),len(base["evaluations"])),(131,25))
        self.assertEqual((len(ix["records"]),len(ix["evaluations"])),(136,27))
        self.assertTrue(all(ix["records"][k]==v for k,v in base["records"].items()))
        self.assertTrue(all(ix["evaluations"][k]==v for k,v in base["evaluations"].items()))
        self.assertTrue(all(ix["roles"][k]==v for k,v in base["roles"].items() if k!="production"))
        self.assertTrue(set(base["roles"]["production"]["capabilities"])<set(ix["roles"]["production"]["capabilities"]))
        self.assertEqual(len(self.legacy._index["records"]),5)
        self.assertEqual(set(registry.query(ix,t.CAP)),set(registry.query(self.legacy._index,t.CAP)))
        self.assertNotEqual(self.api._readback._index_sha,self.legacy._index_sha)
        self.assertRaises(ValueError,c.Consumer,self.legacy)

    def test_progressive_search(self):
        r=self.api.call("search",{"query":"timing"})["result"]
        self.assertEqual(len(r["matches"]),1)
        self.assertEqual(r["matches"][0]["capability"],t.ALIAS)
        self.assertEqual(self.api.call("search",{"query":"nope"})["result"]["matches"],[])
        self.assertEqual(self.api.call("search",{"query":"x"*129})["result"]["state"],"REJECTED")

    def test_all_eight_actual_historical_rows(self):
        sources=self.api.call("describe",{"route":"wsola"})["result"]["historical_sources"]
        results=[self.api.call("evaluate",self.request(route,x["source_sha256"]))["result"]
                 for x in sources for route in t.SOURCE]
        self.assertEqual(len(results),8)
        self.assertEqual(sum(x["paired_frames"] for x in results),408)
        self.assertTrue(all(x["engineering_status"]=="HISTORICAL_PASS" and x["quality_status"]=="NOT_ASSESSED"
                            and x["new_run"]=="NOT_RUN" and x["execution_authority"] is False for x in results))

    def test_explicit_request_and_denial(self):
        for n in ("check","plan","execute","evaluate"):
            v=self.api.call(n,{})["result"]
            p=v.get("plan",v)
            self.assertEqual(p["state"],"NO_CHANGE")
        q=self.request()
        p=self.api.call("plan",q)["result"]
        self.assertEqual(p["state"],"EVALUATION_ONLY")
        self.assertEqual(self.api.call("check",q)["result"]["plan"],p)
        e=self.api.call("execute",q)["result"]
        self.assertEqual(e["state"],"BLOCKED")
        self.assertFalse(e["runner_invoked"])
        self.assertEqual(e["run_status"],"NOT_RUN")
        self.assertEqual(e["plan"],p)

    def test_invalid_rights_geometry_resources(self):
        for k,v in [("mode","PLAN_RENDER"),("scope","PRODUCTION"),("authority_ref","other"),
                    ("resources",dict(t.BUDGET,gpu_bytes=1)),("resources",dict(t.BUDGET,timeout_seconds=6)),
                    ("resources",dict(t.BUDGET,memory_bytes=33554433)),("registry_sha256","0"*64)]:
            q=self.request();q["request"][k]=v
            for n in ("plan","execute"):
                self.assertIn(self.api.call(n,q)["result"]["state"],("REJECTED","BLOCKED"))
        q=self.request();q["route"]="atempo"
        self.assertNotEqual(self.api.call("plan",q)["result"]["state"],"EVALUATION_ONLY")
        q=self.request();q["request"]["artifacts"]["source"]["clock"]["sample_rate_hz"]=44100
        self.assertNotEqual(self.api.call("plan",q)["result"]["state"],"EVALUATION_ONLY")
        self.assertEqual(self.api.call("execute",{"pcm":[0]})["result"]["state"],"REJECTED")
        self.assertEqual(self.api.call("describe",{"route":"wsola","path":"/tmp/audio"})["result"]["state"],"REJECTED")

    def test_cli_sdk_exact_parity(self):
        for op,arg in [("search",{"query":"timing"}),("describe",{"route":"atempo"}),("check",self.request()),
                       ("plan",self.request()),("execute",self.request()),("evaluate",self.request())]:
            code,actual=self.cli(op,arg)
            self.assertEqual(code,0);self.assertEqual(actual,self.api.call(op,arg))
        code,result=self.cli("execute",{"pcm":[0]})
        self.assertEqual(code,2);self.assertEqual(result["result"]["state"],"REJECTED")

    def test_actual_stdio_client(self):
        msgs=[dict(jsonrpc="2.0",id=1,method="initialize",params={"protocolVersion":c.PROTOCOL,"capabilities":{},"clientInfo":{"name":"local-test-agent","version":"1"}}),
              dict(jsonrpc="2.0",method="notifications/initialized"),dict(jsonrpc="2.0",id=2,method="tools/list")]
        calls=[("search",{"query":"timing"}),("describe",{"route":"atempo","source_sha256":self.source}),
               ("check",self.request()),("plan",self.request()),("execute",self.request()),("evaluate",self.request()),
               ("execute",{"path":"x"})]
        for i,(n,a) in enumerate(calls,3):
            msgs.append(dict(jsonrpc="2.0",id=i,method="tools/call",params={"name":n,"arguments":a}))
        p=subprocess.run([sys.executable,str(SCRIPT),"--root",str(ROOT),"mcp"],
                         input="\n".join(c.dumps(x) for x in msgs)+"\n",capture_output=True,text=True,timeout=12)
        self.assertEqual(p.returncode,0,p.stderr)
        responses=[json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(len(responses),2+len(calls))
        self.assertEqual(responses[0]["result"]["protocolVersion"],c.PROTOCOL)
        self.assertEqual([x["name"] for x in responses[1]["result"]["tools"]],list(c.OPERATIONS))
        for res,(n,a) in zip(responses[2:],calls):
            self.assertEqual(json.loads(res["result"]["content"][0]["text"]),self.api.call(n,a))

    def test_transport_bounds_and_handshake(self):
        server=c.Stdio(self.api)
        r=server.handle(dict(jsonrpc="2.0",id=1,method="tools/list"))
        self.assertEqual(r["error"]["code"],-32002)
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b' '* (c.MAX_MESSAGE+1)):
            with self.assertRaises(ValueError):c.decode(raw)
        p=subprocess.run([sys.executable,str(SCRIPT),"--root",str(ROOT),"mcp"],
                         input=b"x"*(c.MAX_MESSAGE+1),capture_output=True,timeout=12)
        self.assertEqual(p.returncode,0)
        self.assertEqual(json.loads(p.stdout)["error"]["message"],"Request byte bound")

    def test_registry_collision_and_stale_anchor(self):
        base=json.loads(self.args["index_raw"]);frag=json.loads(self.args["fragment_raw"])
        fn=lambda b,f,sha:registry.extend_index(b,f,base_sha256=sha,
            verify_git=lambda a:True,verify_evidence=lambda *a:False,verify_qualification=lambda *a:False)
        with self.assertRaises(ValueError):fn(base,frag,"0"*64)
        bad=copy.deepcopy(base);bad["records"][t.CAP]=frag["records"][-1]
        with self.assertRaises(ValueError):fn(bad,frag,registry.sha(registry.canonical(bad)))

if __name__=="__main__":unittest.main()
