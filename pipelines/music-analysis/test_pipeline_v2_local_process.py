"""Actual Linux subprocess controls; no model, production or external calls."""
import json,os,pathlib,sys,tempfile,time,unittest
from song_assets.pipeline_v2_local_process import Limits,run_json

class Actual(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.temp.name)
        self.env=dict(os.environ,CUDA_VISIBLE_DEVICES="",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    def tearDown(self):self.temp.cleanup()
    def run_code(self,code,wall=2,stream=1024,address=128*1024**2,file=4096):
        return run_json([sys.executable,"-I","-S","-c",code],cwd=self.root,env=self.env,limits=Limits(wall,address,stream,file))
    def test_success(self):
        x=self.run_code("print('{\"peak_hz\":440}')")
        self.assertEqual((x["status"],x["exit_code"],x["payload"]),("DONE",0,{"peak_hz":440}))
        self.assertGreater(x["wait4_peak_rss_bytes"],0)
    def test_timeout_group(self):
        code="import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',\"import time,pathlib;time.sleep(1.5);pathlib.Path('escaped').write_text('bad')\"]);time.sleep(10)"
        x=self.run_code(code,wall=1)
        self.assertEqual(x["status"],"TIMEOUT");self.assertEqual(x["exit_code"],-9)
        time.sleep(.8);self.assertFalse((self.root/"escaped").exists())
    def test_combined_stream_cap(self):
        x=self.run_code("import os;os.write(1,b'x'*700);os.write(2,b'y'*700);__import__('time').sleep(5)")
        self.assertEqual(x["status"],"STREAM_LIMIT");self.assertIsNone(x["payload"])
        self.assertEqual(x["stdout_bytes_observed"]+x["stderr_bytes_observed"],1025)
    def test_address_limit(self):
        x=self.run_code("x=bytearray(256*1024**2);print('{}')")
        self.assertEqual(x["status"],"NONZERO_EXIT");self.assertIsNone(x["payload"])
    def test_file_limit(self):
        x=self.run_code("import os;fd=os.open('large',os.O_CREAT|os.O_WRONLY,0o600);n=os.write(fd,b'x'*8192);os.close(fd);raise SystemExit(9 if n!=8192 else 0)")
        self.assertEqual(x["status"],"NONZERO_EXIT");self.assertLessEqual((self.root/"large").stat().st_size,4096)
    def test_file_cap_not_completeness(self):
        x=self.run_code("import os,json;fd=os.open('short',os.O_CREAT|os.O_WRONLY,0o600);n=os.write(fd,b'x'*8192);os.close(fd);print(json.dumps({'written':n}))")
        self.assertEqual(x["status"],"DONE")
        self.assertEqual(x["payload"]["written"],4096)
        self.assertEqual((self.root/"short").stat().st_size,4096)
    def test_output_and_nonzero(self):
        for code,want in [("print('NaN')","INVALID_OUTPUT"),("print('[]')","INVALID_OUTPUT"),("print('{\"x\":1e999}')","INVALID_OUTPUT"),("raise SystemExit(7)","NONZERO_EXIT")]:
            x=self.run_code(code);self.assertEqual(x["status"],want);self.assertIsNone(x["payload"])
    def test_invalid_limits(self):
        with self.assertRaises(ValueError):self.run_code("print('{}')",wall=0)
if __name__=="__main__":unittest.main(verbosity=2)
