import copy,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
import acu_live_consumer as m
def semantic(v):
    q=copy.deepcopy(v);q["result"].pop("worker",None);return q
def cli(store,name,args,admitted=True):
    cmd=[sys.executable,str(Path(m.__file__)), "--store",str(store)]
    if admitted:cmd+=["--admission",m.CLAIM]
    p=subprocess.run(cmd+["call",name],input=m.old.dumps(args).encode(),capture_output=True,timeout=40)
    return p.returncode,json.loads(p.stdout)
def args(s,row):
    return dict(route=m.ROUTE,fixture=row,source_sha256=m.ROWS[row][0],request=s.request(row))
class Tests(unittest.TestCase):
    def test_actual_sdk_cli(self):
        with tempfile.TemporaryDirectory() as d:
            s=m.Service(m.REPO,d,admit=lambda row,req:req==s.request(row))
            report={}
            for row in ("02","03","05"):
                a=args(s,row)
                for op in ("check","plan"):
                    v=s.call(op,a);rc,c=cli(d,op,a);self.assertEqual(rc,0);self.assertEqual(v,c)
                v=s.call("execute",a);rc,c=cli(d,"execute",a);self.assertEqual(rc,0);self.assertEqual(semantic(v),semantic(c))
                if row=="02":self.assertEqual(v["result"]["state"],"NO_CHANGE");self.assertIsNone(v["result"]["output_ref"])
                else:
                    self.assertEqual(v["result"]["state"],"RENDERED")
                    a["output_ref"]=v["result"]["output_ref"];ev=s.call("evaluate",a);rc,e=cli(d,"evaluate",a)
                    self.assertEqual(rc,0);self.assertEqual(ev,e);self.assertEqual(ev["result"]["report"]["quality_status"],"PASS")
                    self.assertFalse(ev["result"]["new_render"])
                    rec,pcm=s.store.get(a["output_ref"]);self.assertEqual(m.sha(pcm),m.ROWS[row][1])
                    report[row]=dict(sdk=v,cli=c,evaluate=ev)
            self.assertEqual(len(list(Path(d).iterdir())),2)
            self.assertEqual(s.call("execute")["result"]["state"],"NO_CHANGE")
            for name,a in (("execute",{**args(s,"03"),"path":"/tmp/not-allowed"}),("execute",{**args(s,"03"),"source_sha256":"0"*64})):
                rc,v=cli(d,name,a);self.assertEqual(rc,2);self.assertEqual(v["result"]["state"],"REJECTED")
            a=args(s,"03");a["request"]["resources"]["gpu_bytes"]=1
            rc,v=cli(d,"execute",a);self.assertEqual(rc,2);self.assertEqual(v["result"]["state"],"REJECTED")
            a=args(s,"03");a["request"]["artifacts"]["target"]["artifact_sha256"]="0"*64
            self.assertEqual(s.call("execute",a)["result"]["state"],"BLOCKED")
            a=args(s,"03");rc,v=cli(d,"execute",a,False);self.assertEqual(rc,0);self.assertEqual(v["result"]["state"],"BLOCKED")
            a["output_ref"]="0"*64;self.assertEqual(s.call("evaluate",a)["result"]["state"],"REJECTED")
            a["output_ref"]=report["05"]["sdk"]["result"]["output_ref"];self.assertEqual(s.call("evaluate",a)["result"]["state"],"REJECTED")
            a["output_ref"]=report["03"]["sdk"]["result"]["output_ref"]
            f=Path(d)/a["output_ref"]/"pcm.f32";original=f.read_bytes();f.write_bytes(b"\0"+original[1:])
            if f.read_bytes()==original:f.write_bytes(b"\1"+original[1:])
            self.assertEqual(s.call("evaluate",a)["result"]["state"],"REJECTED");f.write_bytes(original)
            self.assertEqual(s.call("evaluate",a)["result"]["report"]["quality_status"],"PASS")
            if os.getenv("E01_SDK_EVIDENCE"):Path(os.environ["E01_SDK_EVIDENCE"]).write_text(json.dumps(report,sort_keys=True,indent=2))
        self.assertFalse(Path(d).exists())
    def test_actual_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            s=m.Service(m.REPO,d,admit=lambda row,req:True,timeout=.001)
            a=args(s,"03");v=s.call("execute",a);self.assertEqual(v["result"]["state"],"ROLLED_BACK");self.assertEqual(list(Path(d).iterdir()),[])
            def fault():raise RuntimeError("trusted commit fault")
            s.timeout=30;s.before_commit=fault
            v=s.call("execute",a);self.assertEqual(v["result"]["state"],"ROLLED_BACK");self.assertEqual(list(Path(d).iterdir()),[])
            s.before_commit=None;v=s.call("execute",a);self.assertEqual(v["result"]["state"],"RENDERED")
            self.assertEqual(len(list(Path(d).iterdir())),1)
            self.assertTrue(all(not p.name.startswith(".stage-") for p in Path(d).iterdir()))
            if os.getenv("E01_ROLLBACK_EVIDENCE"):Path(os.environ["E01_ROLLBACK_EVIDENCE"]).write_text(json.dumps(dict(actual_timeout="ROLLED_BACK",actual_precommit_fault="ROLLED_BACK",empty_store_after_each=True,recovery=v),sort_keys=True,indent=2))
        self.assertFalse(Path(d).exists())
    def test_metadata_and_authority(self):
        with tempfile.TemporaryDirectory() as d:
            s=m.Service(m.REPO,d)
            for auth in (None,lambda *a:False,lambda *a:1):
                s.admit=auth;self.assertEqual(s.call("execute",args(s,"03"))["result"]["state"],"BLOCKED")
            self.assertEqual(list(Path(d).iterdir()),[])
            p=subprocess.run([sys.executable,str(Path(m.__file__)),"--worker","03"],capture_output=True,timeout=10)
            self.assertNotEqual(p.returncode,0);self.assertEqual(p.stdout,b"")
            self.assertEqual(m.handle(s,{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}})["error"]["code"],-32602)
            self.assertEqual(m.handle(s,{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{"_meta":{m.META+"protocolVersion":"1900-01-01",m.META+"clientCapabilities":{}}}})["error"]["code"],-32022)

