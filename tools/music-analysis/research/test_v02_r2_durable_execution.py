import pathlib,tempfile,unittest,sys
import v02_durable_job as d
from v02_r2_durable_execution import import_context,context_bytes

class Import(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name)/"job";self.root.mkdir(mode=0o700)
        self.data=pathlib.Path(self.tmp.name)/"context.json"
        self.data.write_bytes(context_bytes({"format":"audio-kg-v02-r2-advisory-context/1","acceptedClaims":0,"dispatch_authorized":False,"source_sha256":"d"*64,"scope":"REVIEW_GUIDANCE_ONLY_NOT_SONG_TRUTH"}))
        work=pathlib.Path(self.tmp.name)/"worker.py"
        work.write_text("import pathlib,os,sys\np=pathlib.Path(os.environ['AUDIO_KG_ATTEMPT_DIR'])/'context.json'\nb=pathlib.Path(sys.argv[1]).read_bytes()\nif sys.argv[2]=='build': p.write_bytes(b)\nelse: assert p.read_bytes()==b\n")
        z={"format":"audio-kg-v02-durable-job/1","admission_sha256":"a"*64,"head":"b"*40,
           "membership_sha256":"c"*64,"limits":{"attempts":1,"wall_seconds":10,"output_bytes":24576,"min_memory_bytes":1,"min_disk_bytes":1,"file_bytes":1048576},
           "steps":[{"id":"context","source_sha256":"d"*64,"recipe_sha256":"e"*64,
             "argv":[sys.executable,str(work),str(self.data),"build"],"verify_argv":[sys.executable,str(work),str(self.data),"verify"],
             "input_pins":{str(work):d.digest(work),str(self.data):d.digest(self.data)},"attempts":1,"wall_seconds":10,"output_bytes":24576}]}
        raw=d.canonical(z);(self.root/"plan.json").write_bytes(raw);self.pin=d.sha(raw)
    def test_idempotent(self):
        self.assertEqual(d.run(self.root,self.pin),"DONE")
        a=import_context(self.root,self.pin,"context")
        p=self.root/"imports"/(a["receipt_id"]+".json");stamp=p.stat().st_mtime_ns
        self.assertEqual(import_context(self.root,self.pin,"context"),a)
        self.assertEqual(p.stat().st_mtime_ns,stamp)
        self.assertEqual(d.run(self.root,self.pin),"DONE")
        self.assertEqual(d.status(self.root,self.pin)["reserved"]["attempts"],1)
        self.assertFalse(a["canonical_import"]);self.assertFalse(a["dispatch_authorized"])
    def test_missing_and_lease(self):
        with self.assertRaises(ValueError):import_context(self.root,self.pin,"context")
        with d.lease(self.root):
            with self.assertRaisesRegex(ValueError,"leased"):import_context(self.root,self.pin,"context")
    def test_tamper_output(self):
        self.assertEqual(d.run(self.root,self.pin),"DONE")
        (self.root/"context/1/outputs/context.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError,"completed output drift"):import_context(self.root,self.pin,"context")
    def test_tamper_receipt(self):
        self.assertEqual(d.run(self.root,self.pin),"DONE")
        a=import_context(self.root,self.pin,"context")
        (self.root/"imports"/(a["receipt_id"]+".json")).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError,"immutable import drift"):import_context(self.root,self.pin,"context")
    def test_no_import_scope_upgrade(self):
        self.assertEqual(d.run(self.root,self.pin),"DONE")
        with self.assertRaises(ValueError):import_context(self.root,"0"*64,"context")
        with self.assertRaises(ValueError):import_context(self.root,self.pin,"other")
    def test_wrong_source_valid_artifact(self):
        payload={"format":"audio-kg-v02-r2-advisory-context/1","acceptedClaims":0,"dispatch_authorized":False,
                 "source_sha256":"f"*64,"scope":"REVIEW_GUIDANCE_ONLY_NOT_SONG_TRUTH"}
        self.data.write_bytes(context_bytes(payload))
        z=d.read(self.root/"plan.json");z["steps"][0]["input_pins"][str(self.data)]=d.digest(self.data)
        raw=d.canonical(z);(self.root/"plan.json").write_bytes(raw);self.pin=d.sha(raw)
        self.assertEqual(d.run(self.root,self.pin),"DONE")
        with self.assertRaisesRegex(ValueError,"context source binding"):import_context(self.root,self.pin,"context")
