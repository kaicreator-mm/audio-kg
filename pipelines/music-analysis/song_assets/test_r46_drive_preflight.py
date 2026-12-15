import pathlib, shutil, subprocess, tempfile, unittest, wave
from unittest.mock import patch
import numpy as np
from .r46_drive_preflight import native_preflight, sha, canonical


class PreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.p=pathlib.Path(cls.tmp.name)/'fixture.wav'
        x=(2000*np.sin(2*np.pi*220*np.arange(44100)/44100)).astype('<i2')
        with wave.open(str(cls.p),'wb') as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100)
            w.writeframes(np.column_stack((x,x)).astype('<i2').tobytes())
        raw=cls.p.read_bytes();pcm=np.column_stack((x,x)).astype('<f4')/32768
        ff=pathlib.Path(shutil.which('ffmpeg'));fp=pathlib.Path(shutil.which('ffprobe'))
        version=subprocess.check_output([str(ff),'-version']).decode().splitlines()[0]
        r=dict(source_sha256=sha(raw),pcm_sha256=sha(pcm.tobytes()),rate=44100,channels=2,frames=44100,decoder_sha256=sha(ff.read_bytes()),probe_sha256=sha(fp.read_bytes()),decoder=version,role='target',rights='PRIVATE_OBSERVATION_ONLY',protected=[[0,44100]])
        r['clock_id']=sha(canonical(dict(source_sha256=r['source_sha256'],pcm_sha256=r['pcm_sha256'],rate=44100,channels=2,frames=44100,decoder=version,format='f32le',no_resampling=True)))
        cls.r=r
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def call(self,**changes):
        r=dict(self.r,**changes);return native_preflight(self.p,r,sha(canonical(r)))
    def test_verified_hold(self):
        q=self.call();self.assertEqual(q['reason'],'REAL_ROUTE_NOT_ADMITTED',q)
        self.assertTrue(q['pcm_verified']);self.assertTrue(q['clock_verified']);self.assertFalse(q['execution_authority'])
        self.assertEqual(sha(self.p.read_bytes()),self.r['source_sha256'])
    def test_receipt_pin(self):self.assertEqual(native_preflight(self.p,self.r,'bad')['reason'],'RECEIPT_PIN')
    def test_source_pin(self):self.assertEqual(self.call(source_sha256='0'*64)['reason'],'SOURCE_PIN')
    def test_decoder_pin(self):self.assertEqual(self.call(decoder_sha256='0'*64)['reason'],'DECODER_PIN')
    def test_pcm_pin(self):self.assertEqual(self.call(pcm_sha256='0'*64)['reason'],'PCM_PIN')
    def test_clock_pin(self):self.assertEqual(self.call(clock_id='0'*64)['reason'],'CLOCK_PIN')
    def test_protection(self):self.assertEqual(self.call(protected=[])['reason'],'READ_ONLY_SCOPE')
    def test_timeout(self):
        with patch('song_assets.r46_drive_preflight.subprocess.run',side_effect=subprocess.TimeoutExpired('ffmpeg',1)):
            self.assertEqual(self.call()['reason'],'TIME_BUDGET')
    def test_wrong_native_rate(self):self.assertEqual(self.call(rate=48000,frames=48000,protected=[[0,48000]])['reason'],'NATIVE_STREAM_GEOMETRY')
if __name__=='__main__':unittest.main()
