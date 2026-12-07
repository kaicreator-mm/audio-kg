"""Reproduce actual V01 observed limit mismatch on constructed bytes only."""
import os,pathlib,sys,tempfile,unittest
import p09_native_mix as native
from song_assets.pipeline_v2_local_process import Limits,run_json,MAX_FILE_BYTES
MIB=1024**2
class NativeOutputLimit(unittest.TestCase):
    def test_cohort_geometry(self):
        for n in (8199983,10713125,12653568,4525056,44100*360):
            clock=dict(frame_count=n,sample_rate_hz=44100,source_channels=2)
            for stage,size in (("prepare",n*8),("mix_cpu",native.sap.mapped(n,44100,22050)*8)):
                budget=((size+MIB-1)//MIB+16)*MIB
                cap=native.file_limit(stage,clock,dict(output_bytes=budget))
                self.assertGreaterEqual(cap,size);self.assertLessEqual(cap,min(budget,MAX_FILE_BYTES))
                with self.assertRaisesRegex(ValueError,"file limit"):
                    native.file_limit(stage,clock,dict(output_bytes=size-1))
    def test_actual_os_limit_reproduction(self):
        # Same length as failed G04 f32 stereo PCM; constructed zeros, no real audio.
        n=10713125*8;clock=dict(frame_count=10713125,sample_rate_hz=44100,source_channels=2)
        cap=native.file_limit("prepare",clock,dict(output_bytes=90*MIB))
        with tempfile.TemporaryDirectory() as d:
            code="import os,json,sys; n=int(sys.argv[1]); f=open('pcm','wb'); chunk=b'\\x00'*1048576; remaining=n;\nwhile remaining:\n k=min(len(chunk),remaining); assert f.write(chunk[:k])==k; remaining-=k\nf.flush(); os.fsync(f.fileno()); f.close(); print(json.dumps({'bytes':os.stat('pcm').st_size}))"
            def call(limit):
                return run_json([sys.executable,"-I","-S","-c",code,str(n)],cwd=d,env=dict(os.environ,CUDA_VISIBLE_DEVICES=""),limits=Limits(20,256*MIB,4096,limit))
            old=call(64*MIB);self.assertEqual(old["status"],"NONZERO_EXIT");self.assertLessEqual((pathlib.Path(d)/"pcm").stat().st_size,64*MIB)
            (pathlib.Path(d)/"pcm").unlink()
            new=call(cap);self.assertEqual(new["status"],"DONE");self.assertEqual(new["payload"]["bytes"],n)
            self.assertEqual((pathlib.Path(d)/"pcm").stat().st_size,n)
    def test_absolute_cap(self):
        with self.assertRaises(ValueError):Limits(10,256*MIB,4096,MAX_FILE_BYTES+1).check()
if __name__=="__main__":unittest.main()
