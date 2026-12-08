"""Actual Linux process/fault tests, no audio or provider access."""
import json, os, pathlib, signal, subprocess, sys, tempfile, time, unittest
import v02_durable_job as m

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)/"job";self.root.mkdir(mode=0o700)
        self.worker=pathlib.Path(self.tmp.name)/"worker.py"
        self.worker.write_text("import os,pathlib,sys,time\np=pathlib.Path(os.environ['AUDIO_KG_ATTEMPT_DIR'])\nif sys.argv[1]=='verify':\n assert (p/'asset').read_text()=='complete'\nelse:\n (p/'half').write_text('partial')\n time.sleep(float(sys.argv[2]))\n (p/'asset').write_text('complete')\n")
        self.argv=[sys.executable,str(pathlib.Path(m.__file__).resolve())]
    def tearDown(self):
        self.tmp.cleanup()
    def plan(self,delay="0",attempts=2,cap=2,mem=1,steps=1):
        def step(k):
            return dict(id="s"+str(k),source_sha256="a"*64,recipe_sha256="b"*64,
                        argv=[sys.executable,str(self.worker),"run",delay],
                        verify_argv=[sys.executable,str(self.worker),"verify"],
                        input_pins={str(self.worker):m.digest(self.worker)},
                        attempts=attempts,wall_seconds=8,output_bytes=1024)
        z=dict(format="audio-kg-v02-durable-job/1",admission_sha256="c"*64,head="d"*40,
               membership_sha256="e"*64,steps=[step(k) for k in range(steps)],
               limits=dict(attempts=cap,wall_seconds=8*cap,output_bytes=1024*cap,
                           min_memory_bytes=mem,min_disk_bytes=1,file_bytes=1024*1024))
        raw=m.canonical(z);(self.root/"plan.json").write_bytes(raw);self.pin=m.sha(raw)
    def cmd(self,action):
        return self.argv+[action,str(self.root),self.pin]
    def wait(self,predicate,seconds=10):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if predicate():return
            time.sleep(.03)
        self.fail("condition timeout")
    def test_completed_no_replay_and_tamper(self):
        self.plan(steps=2)
        self.assertEqual(m.run(self.root,self.pin),"DONE")
        self.assertEqual(m.run(self.root,self.pin),"DONE")
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],2)
        (self.root/"s0/1/outputs/asset").write_text("drift")
        with self.assertRaisesRegex(ValueError,"completed output drift"):m.run(self.root,self.pin)
    def test_disconnect_launch(self):
        self.plan(delay=".4")
        p=subprocess.run(self.cmd("launch"),capture_output=True,check=True,text=True)
        self.assertGreater(json.loads(p.stdout),0)
        self.wait(lambda:(self.root/"s0/1/terminal.json").is_file())
        self.assertEqual(m.status(self.root,self.pin)["states"]["s0"],"DONE")
    def test_kill_half_write_lease_resume(self):
        self.plan(delay="1")
        p=subprocess.Popen(self.cmd("run"),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.wait(lambda:(self.root/"s0/1/outputs/half").is_file())
        p.kill();p.wait()
        # Real surviving foreground process still owns lease.
        with self.assertRaisesRegex(ValueError,"leased"):m.run(self.root,self.pin)
        self.wait(lambda:(self.root/"s0/1/outputs/asset").is_file())
        def unlocked():
            return m.status(self.root,self.pin)["lease"]=="FREE"
        self.wait(unlocked)
        self.assertFalse((self.root/"s0/1/terminal.json").exists())
        self.assertEqual(m.run(self.root,self.pin),"DONE")
        self.assertEqual(m.read(self.root/"s0/1/terminal.json")["state"],"INTERRUPTED")
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],2)
    def test_resource_failure(self):
        self.plan(mem=2**50)
        with self.assertRaisesRegex(ValueError,"resources unavailable"):m.run(self.root,self.pin)
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],0)
    def test_budget(self):
        self.plan(cap=1,steps=2)
        with self.assertRaisesRegex(ValueError,"aggregate reservation"):m.run(self.root,self.pin)
        self.assertEqual(m.status(self.root,self.pin)["states"],{"s0":"DONE","s1":"PENDING"})
    def test_plan_and_input_drift(self):
        self.plan()
        self.worker.write_text("changed")
        with self.assertRaisesRegex(ValueError,"input pin drift"):m.run(self.root,self.pin)
        (self.root/"plan.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"plan pin drift"):m.run(self.root,self.pin)
    def test_failed_validator_not_replayed(self):
        self.plan()
        z=json.loads((self.root/"plan.json").read_bytes())
        z["steps"][0]["verify_argv"]=[sys.executable,"-c","raise SystemExit(1)"]
        raw=m.canonical(z);(self.root/"plan.json").write_bytes(raw);self.pin=m.sha(raw)
        self.assertEqual(m.run(self.root,self.pin),"FAILED")
        self.assertEqual(m.run(self.root,self.pin),"FAILED")
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],1)

    def test_orphan_watchdog_releases_lease(self):
        self.plan(delay="30",attempts=1,cap=1)
        z=json.loads((self.root/"plan.json").read_bytes())
        z["steps"][0]["wall_seconds"]=2
        raw=m.canonical(z);(self.root/"plan.json").write_bytes(raw);self.pin=m.sha(raw)
        p=subprocess.Popen(self.cmd("run"),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.wait(lambda:(self.root/"s0/1/outputs/half").is_file())
        p.kill();p.wait()
        with self.assertRaisesRegex(ValueError,"leased"):m.run(self.root,self.pin)
        def released():
            return m.status(self.root,self.pin)["lease"]=="FREE"
        self.wait(released,seconds=5)
        self.assertFalse((self.root/"s0/1/outputs/asset").exists())
        self.assertEqual(m.run(self.root,self.pin),"INTERRUPTED")
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],1)
    def test_output_over_budget_terminal(self):
        self.plan()
        z=json.loads((self.root/"plan.json").read_bytes())
        z["steps"][0]["output_bytes"]=1
        raw=m.canonical(z);(self.root/"plan.json").write_bytes(raw);self.pin=m.sha(raw)
        self.assertEqual(m.run(self.root,self.pin),"FAILED")
        self.assertEqual(m.run(self.root,self.pin),"FAILED")
        self.assertEqual(m.read(self.root/"s0/1/terminal.json")["reason"],"output budget")
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],1)

    def test_live_status_no_duplicate(self):
        self.plan(delay="1")
        p=subprocess.Popen(self.cmd("run"),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.wait(lambda:(self.root/"s0/1/outputs/half").is_file())
        z=m.status(self.root,self.pin)
        self.assertEqual(z["lease"],"BUSY")
        self.assertEqual(z["states"],{"s0":"RUNNING_OR_FINALIZING"})
        self.assertEqual(z["reserved"]["attempts"],1)
        with self.assertRaisesRegex(ValueError,"leased"):m.run(self.root,self.pin)
        self.assertEqual(p.wait(timeout=10),0)
        self.assertEqual(m.status(self.root,self.pin)["states"],{"s0":"DONE"})
    def test_kill_before_reservation_publish(self):
        self.plan(attempts=1,cap=1)
        # Real process death in the reservation transaction before rename.
        code="import os,pathlib,sys; import v02_durable_job as m; root=pathlib.Path(sys.argv[1]); old=m.os.rename; m.os.rename=lambda *a:os._exit(93); m.run(root,sys.argv[2])"
        p=subprocess.run([sys.executable,"-c",code,str(self.root),self.pin],cwd=pathlib.Path(m.__file__).parent)
        self.assertEqual(p.returncode,93)
        self.assertEqual(len(list(self.root.glob(".reservation-*"))),1)
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],0)
        self.assertEqual(m.run(self.root,self.pin),"DONE")
        self.assertEqual(len(list(self.root.glob(".reservation-*"))),0)
        self.assertEqual(m.status(self.root,self.pin)["reserved"]["attempts"],1)

if __name__=="__main__":unittest.main(verbosity=2)

