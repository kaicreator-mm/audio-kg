"""Actual relay FFmpeg/FFprobe integration on short synthetic audio only."""
import hashlib,math,pathlib,shutil,struct,subprocess,tempfile,unittest,wave
from shared_pipeline.bounded_input import SourceSnapshot,probe_audio,decode_pcm
from shared_pipeline.contracts import SR,Reject,sha_file
P=pathlib.Path
class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=P(self.tmp.name)
        self.ff=shutil.which('ffmpeg');self.fp=shutil.which('ffprobe')
        self.assertTrue(self.ff and self.fp)
        self.src=self.d/'source.wav'
        with wave.open(str(self.src),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes(b''.join(struct.pack('<hh',round(9000*math.sin(i*2*math.pi*220/44100)),round(5000*math.sin(i*2*math.pi*330/44100))) for i in range(44100)))
    def snap(self,p):
        work=P(tempfile.mkdtemp(dir=self.d));return SourceSnapshot(p,work,sha_file(p))
    def compare(self,p):
        s=self.snap(p);m,e=probe_audio(s,self.fp);rows=[]
        for mode,ch in [('mono',1),('stereo',2)]:
            raw=decode_pcm(s,self.ff,m,e,mode)
            old=subprocess.run([self.ff,'-v','error','-nostdin','-i',str(p),'-map','0:a:0','-t','600','-ac',str(ch),'-ar',str(SR),'-f','f32le','-'],check=True,capture_output=True).stdout
            self.assertEqual(raw,old);rows.append(len(raw)//(ch*4))
        self.assertEqual(rows[0],rows[1]);s.verify();s.verify_original();return rows
    def test_wav(self):self.assertEqual(self.compare(self.src),[SR,SR])
    def test_flac_mp3(self):
        for ext in ('flac','mp3'):
            p=self.d/('source.'+ext)
            subprocess.run([self.ff,'-v','error','-nostdin','-i',str(self.src),str(p)],check=True,timeout=20)
            self.assertEqual(self.compare(p),[SR,SR])
    def test_truncated_snapshot(self):
        p=self.d/'truncated.wav';raw=self.src.read_bytes();p.write_bytes(raw[:len(raw)//3])
        with self.assertRaises(Reject):self.snap(p)
    def test_declared_frame_mismatch(self):
        s=self.snap(self.src);m,e=probe_audio(s,self.fp)
        with self.assertRaises(Reject) as cm:decode_pcm(s,self.ff,m,e|{'duration_ts':e['duration_ts']+100},'mono')
        self.assertEqual(cm.exception.code,'LOSSLESS_FRAME_COUNT_MISMATCH')
if __name__=='__main__':unittest.main()
