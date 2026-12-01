"""Shared CPU candidate contracts. Stdlib parts run anywhere; audio/decoder
parts need the pinned FFmpeg and librosa (qualified CPU host)."""
import json,os,pathlib,subprocess,sys,tempfile,unittest,wave
from unittest.mock import patch
P=pathlib.Path
HERE=P(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from shared_pipeline import contracts as c,publication as pub
from shared_pipeline.contracts import Reject
H=lambda ch:ch*64
def inputs(plan=H('a'),ctx=H('b')):return {'format':'shared-stage-inputs/1','plan':plan,'context':ctx,'cpu_packages':{'numpy':'x'},'ffmpeg':'y'}
class Ledger(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=P(self.t.name);self.db=pub.open_db(self.root/'x.sqlite')
    def tearDown(self):self.db.close();self.t.cleanup()
    def test_stage_identity_binds_everything(self):
        i=inputs();k=pub.stage_identity('acoustic',i,H('c'))
        self.assertEqual(k,pub.stage_identity('acoustic',dict(i),H('c')))
        for other in (pub.stage_identity('production',i,H('c')),pub.stage_identity('acoustic',inputs(plan=H('d')),H('c')),pub.stage_identity('acoustic',inputs(ctx=H('e')),H('c')),pub.stage_identity('acoustic',i,H('f'))):self.assertNotEqual(k,other)
    def test_publish_done_reused_drift_tamper(self):
        src,h='s',H('1');calls=[]
        out,r=pub.publish(self.db,src,h,'acoustic',inputs(),H('c'),lambda:calls.append(1) or {'v':1},lambda o:None);self.assertEqual((r['status'],len(calls)),('DONE',1))
        out2,r2=pub.publish(self.db,src,h,'acoustic',inputs(),H('c'),lambda:self.fail('must replay'),lambda o:None);self.assertEqual((r2['status'],out2),('REUSED',{'v':1}))
        # Different inputs are a different identity: a new row, never a reuse or a mix.
        out3,r3=pub.publish(self.db,src,h,'acoustic',inputs(plan=H('9')),H('c'),lambda:{'v':2},lambda o:None);self.assertEqual((r3['status'],out3),('DONE',{'v':2}))
        self.assertEqual(self.db.execute('SELECT count(*) FROM stage').fetchone()[0],2)
        con=self.db;stored=con.execute("SELECT inputs FROM stage_binding WHERE identity=?", (r['identity'],)).fetchone()[0]
        con.execute("UPDATE stage_binding SET inputs=? WHERE identity=?",(stored.replace(H('a'),H('9')),r['identity']));con.commit()
        # Tampered stored inputs change the recomputed identity: the integrity reader refuses first.
        with self.assertRaises(ValueError) as e:pub.publish(self.db,src,h,'acoustic',inputs(),H('c'),lambda:{'v':1},lambda o:None)
        self.assertIn('integrity drift',str(e.exception))
        con.execute("UPDATE stage_binding SET inputs=? WHERE identity=?",(stored,r['identity']));con.commit()
        payload=con.execute("SELECT payload FROM stage WHERE identity=?",(r['identity'],)).fetchone()[0];con.execute("UPDATE stage SET payload=? WHERE identity=?",(payload[:-1]+'2}',r['identity']));con.commit()
        with self.assertRaises(ValueError):pub.publish(self.db,src,h,'acoustic',inputs(),H('c'),lambda:{'v':1},lambda o:None)
    def test_failed_stage_leaves_no_row_and_no_completion(self):
        def boom():raise Reject('INJECTED')
        with self.assertRaises(Reject):pub.publish(self.db,'s',H('1'),'acoustic',inputs(),H('c'),boom,lambda o:None)
        self.assertEqual(self.db.execute('SELECT count(*) FROM stage').fetchone()[0],0);self.assertEqual(self.db.execute('SELECT stage,status,error FROM attempt').fetchall(),[('acoustic','FAILED','INJECTED')])
    def test_completion_atomic_and_conflict(self):
        st={'acoustic':{'identity':H('a'),'payload_sha256':H('b')}}
        self.assertEqual(pub.complete(self.db,'s',H('p'),H('1'),H('c'),pub.measurement_set(st)),'WRITTEN');self.assertEqual(pub.complete(self.db,'s',H('p'),H('1'),H('c'),pub.measurement_set(st)),'UNCHANGED')
        with self.assertRaises(Reject) as e:pub.complete(self.db,'s',H('p'),H('1'),H('z'),pub.measurement_set(st))
        self.assertEqual(e.exception.code,'COMPLETION_CONFLICT');self.assertEqual(self.db.execute('SELECT count(*) FROM completion').fetchone()[0],1)
import shutil
AUDIO=shutil.which('ffmpeg') and shutil.which('ffprobe')
class Sources(unittest.TestCase):
    def setUp(self):self.t=tempfile.TemporaryDirectory();self.root=P(self.t.name)
    def tearDown(self):self.t.cleanup()
    def test_recipe_v3_complete_bounded_decode(self):
        from shared_pipeline.bounded_input import decode_pcm
        snap=type('S',(),{'path':P('/w/snapshot.wav')})()
        meta={'duration_s':1.,'codec':'pcm_s16le','sample_rate':22050}
        exact={'duration_ts':22050,'time_base':'1/22050'}
        for mode,channels in [('mono',1),('stereo',2)]:
            raw=bytes(c.SR*4*channels)
            with patch('shared_pipeline.bounded_input.run_decoder',return_value=raw) as decoder:
                self.assertEqual(decode_pcm(snap,P('/usr/bin/ffmpeg'),meta,exact,mode),raw)
                args,timeout,cap=decoder.call_args.args
                self.assertEqual(list(map(str,args)),['/usr/bin/ffmpeg','-v','error','-nostdin','-xerror','-i','/w/snapshot.wav','-map','0:a:0','-ac',str(channels),'-ar','22050','-f','f32le','-'])
                self.assertEqual((timeout,cap),(120,c.MAX_SECONDS*c.SR*4*channels))
        self.assertEqual(c.RECIPE['format'],'shared-decode-recipe/3')
    def test_decoder_cap_timeout_failure(self):
        from shared_pipeline.bounded_input import run_decoder
        with self.assertRaises(Reject) as e:run_decoder([sys.executable,'-c','import sys;sys.stdout.buffer.write(b"x"*1000000)'],30,1000)
        self.assertEqual(e.exception.code,'DECODE_OUTPUT_EXCEEDS_BOUND')
        with self.assertRaises(Reject) as e:run_decoder([sys.executable,'-c','import time;time.sleep(5)'],1,10**6)
        self.assertEqual(e.exception.code,'DECODER_TIMEOUT')
        with self.assertRaises(Reject) as e:run_decoder([sys.executable,'-c','import sys;sys.exit(3)'],30,10**6)
        self.assertEqual(e.exception.code,'DECODER_FAILED')
        with self.assertRaises(Reject) as e:run_decoder([sys.executable,'-c','import sys;sys.stderr.write("decode error");sys.stdout.buffer.write(b"ok")'],30,10**6)
        self.assertEqual(e.exception.code,'DECODER_FAILED');self.assertEqual(run_decoder([sys.executable,'-c','import sys;sys.stdout.buffer.write(b"ok")'],30,10**6),b'ok')
    def test_snapshot_bounds_and_drift(self):
        from shared_pipeline.bounded_input import SourceSnapshot
        src=self.root/'a.wav'
        with wave.open(str(src),'wb') as w:
            w.setparams((1,2,22050,22050,'NONE',''));w.writeframes(bytes(44100))
        with self.assertRaises(Reject) as e:SourceSnapshot(src,self.root,H('0'))
        self.assertEqual(e.exception.code,'EXPECTED_CONTENT_MISMATCH')
        big=self.root/'big.wav'
        with open(big,'wb') as f:f.truncate(c.MAX_BYTES+1)
        with self.assertRaises(Reject) as e:SourceSnapshot(big,self.root)
        self.assertEqual(e.exception.code,'SOURCE_SIZE_OUT_OF_PROFILE')
        empty=self.root/'e.wav';empty.write_bytes(b'')
        with self.assertRaises(Reject):SourceSnapshot(empty,self.root)
        work=self.root/'valid';work.mkdir()
        snap=SourceSnapshot(src,work);self.assertEqual(oct(snap.path.stat().st_mode&0o777),'0o400');self.assertFalse(snap.path.stat().st_mode&0o222)
        with src.open('ab') as f:f.write(b'x')
        with self.assertRaises(Reject) as e:snap.verify_original()
        self.assertEqual(e.exception.code,'ORIGINAL_STAT_DRIFT')
if __name__=='__main__':unittest.main()
