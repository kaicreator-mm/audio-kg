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

    def mcp_calls(self,calls):
        msgs=[dict(jsonrpc="2.0",id=1,method="initialize",params={"protocolVersion":c.PROTOCOL,"capabilities":{},"clientInfo":{"name":"focused-test","version":"1"}}),
              dict(jsonrpc="2.0",method="notifications/initialized")]
        for i,(n,args) in enumerate(calls,2):
            msgs.append(dict(jsonrpc="2.0",id=i,method="tools/call",params={"name":n,"arguments":args}))
        p=subprocess.run([sys.executable,str(SCRIPT),"--root",str(ROOT),"mcp"],
                         input="\n".join(c.dumps(x) for x in msgs)+"\n",capture_output=True,text=True,timeout=12)
        self.assertEqual(p.returncode,0,p.stderr)
        res=[json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(len(res),len(calls)+1)
        return [r["result"] for r in res[1:]]

    def test_rejection_state_all_decision_transports(self):
        stale=self.request();stale["request"]["registry_sha256"]=self.legacy._index_sha
        wrong=self.request();wrong["route"]="atempo"
        resource=self.request();resource["request"]["resources"]["cpu_threads"]=2
        unknown=self.request();unknown["source_sha256"]="0"*64
        calls=[(n,q) for q in (stale,wrong,resource,unknown) for n in ("check","plan","execute","evaluate")]
        for (n,q),m in zip(calls,self.mcp_calls(calls)):
            sdk=self.api.call(n,q);code,cli=self.cli(n,q)
            self.assertEqual(c.decision_state(sdk),"REJECTED",(n,q))
            self.assertEqual((code,m["isError"]),(2,True))
            self.assertEqual(sdk,cli)
            self.assertEqual(sdk,json.loads(m["content"][0]["text"]))

    def test_expected_decision_states_not_transport_errors(self):
        q=self.request();denied=self.request();denied["request"]["authority_ref"]="unknown"
        calls=[(n,{}) for n in ("check","plan","execute","evaluate")]+[(n,q) for n in ("check","plan","execute","evaluate")]+[(n,denied) for n in ("check","plan","execute","evaluate")]
        expected=["NO_CHANGE"]*4+["EVALUATION_ONLY","EVALUATION_ONLY","BLOCKED","EVALUATION_ONLY"]+["BLOCKED"]*4
        for (n,args),state,m in zip(calls,expected,self.mcp_calls(calls)):
            sdk=self.api.call(n,args);code,cli=self.cli(n,args)
            self.assertEqual(c.decision_state(sdk),state,(n,args))
            self.assertEqual((code,m["isError"]),(0,False))
            self.assertEqual(sdk,cli)
            self.assertEqual(sdk,json.loads(m["content"][0]["text"]))

    def test_nonfinite_and_invalid_id_continuation(self):
        for raw in (b'{"id":1e999}',b'{"nested":[-1e999]}',b'{"x":NaN}'):
            with self.assertRaises(ValueError):c.decode(raw)
        self.assertEqual(c.decode(b'{"x":1e2}')["x"],100.0)
        lines=['{"jsonrpc":"2.0","id":1e999,"method":"ping"}',
               '{"jsonrpc":"2.0","id":3,"method":"ping"}',
               '{"jsonrpc":"2.0","id":1.5,"method":"ping"}',
               '{"jsonrpc":"2.0","id":4,"method":"ping"}',
               '{"jsonrpc":"2.0","id":true,"method":"ping"}',
               '{"jsonrpc":"2.0","id":"ok","method":"ping"}']
        p=subprocess.run([sys.executable,str(SCRIPT),"--root",str(ROOT),"mcp"],
                         input="\n".join(lines)+"\n",capture_output=True,text=True,timeout=12)
        self.assertEqual(p.returncode,0,p.stderr)
        r=[json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(len(r),6)
        self.assertEqual((r[0]["id"],r[0]["error"]["code"]),(None,-32700))
        self.assertEqual((r[2]["id"],r[2]["error"]["code"]),(None,-32600))
        self.assertEqual((r[4]["id"],r[4]["error"]["code"]),(None,-32600))
        self.assertEqual([r[i]["id"] for i in (1,3,5)],[3,4,"ok"])
        self.assertTrue(all(r[i]["result"]=={} for i in (1,3,5)))

if __name__=="__main__":unittest.main()
