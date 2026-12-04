"""Controlled phase receipt tests, no real model execution or admission."""
import json,pathlib,sqlite3,tempfile,types,unittest,sys
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[1]))
import sap,live_alignment
class TestLiveAlignment(unittest.TestCase):
    def test_phase_receipt_and_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            root=P(td);work=root/"phase-demucs";work.mkdir()
            run=types.SimpleNamespace(root=root,plan="a"*64,config_sha256="b"*64)
            q={"phase":"demucs","plan":"c"*64,"config_sha256":run.config_sha256,"arm":"stage-major","runtime":"d"*64,"inputs":{"admitted-01":{"separation_input":{"sha256":"e"*64}}},"limits":{"memory_max":100}}
            sap.put_json(work/"request.json",q);rq=sap.file_sha(work/"request.json")
            z={"request_sha256":rq,"runtime":q["runtime"],"outputs":{"admitted-01":{"vocals":{"sha256":"f"*64}}}}
            sap.put_json(work/"child-result.json",z);rp=sap.file_sha(work/"child-result.json")
            s={"request_sha256":rq,"result_sha256":rp,"exit_code":0,"result":"success","active_state":"inactive","main_pid":0,"control_pid":0,"effective_limits":q["limits"],"memory_peak":99,"swap_peak":0,"invocation_id":"1"*32}
            sap.put_json(work/"supervision.json",s)
            t={"runtime":q["runtime"],"request_sha256":rq,"result_sha256":rp,"phase_timing":{"fixture":True}}
            sap.put_json(work/"child-timing.json",t)
            ledger={"phase":"demucs","plan":run.plan,"runtime":q["runtime"],"terminal":sap.file_sha(work/"supervision.json"),"inputs":q["inputs"],"outputs":z["outputs"]}
            db=sqlite3.connect(root/"orchestration.sqlite")
            with db:
                db.execute("create table phase(name text,receipt text)")
                db.execute("insert into phase values(?,?)",("demucs",json.dumps(ledger)))
            db.close()
            report={"plan_sha256":q["plan"],"phases":[{"phase":"demucs","child_timing":t,"invocation_id":s["invocation_id"]}]}
            self.assertEqual(live_alignment.phase_evidence(run,report,"demucs")[0],ledger)
            bad=json.loads(json.dumps(report));bad["phases"][0]["child_timing"]["phase_timing"]={"fixture":False}
            with self.assertRaisesRegex(ValueError,"timing report binding"):live_alignment.phase_evidence(run,bad,"demucs")
            (work/"supervision.json").write_text(json.dumps(dict(s,exit_code=1)))
            with self.assertRaises(ValueError):live_alignment.phase_evidence(run,report,"demucs")
    def test_no_arbitrary_scope(self):
        with self.assertRaisesRegex(ValueError,"live scope resolver"):
            live_alignment.LiveAlignmentScope(None,None,None,None,lambda a,r:True)
