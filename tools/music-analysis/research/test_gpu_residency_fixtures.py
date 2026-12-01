import pathlib,tempfile,unittest,wave
from gpu_residency_fixtures import generate,sha
class Test(unittest.TestCase):
    def test_reproducible_and_bounded(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);a=generate(p/'a');b=generate(p/'b')
            self.assertEqual(a,b);self.assertEqual(sha(p/'a/manifest.json'),sha(p/'b/manifest.json'))
            self.assertEqual(len(a['files']),4)
            for x in a['files']:
                with wave.open(str(p/'a'/x['file']),'rb') as w:
                    self.assertEqual((w.getframerate(),w.getnchannels(),w.getnframes(),w.getsampwidth()),(x['sample_rate'],x['channels'],x['frames'],2))
                    self.assertEqual(len(w.readframes(x['frames'])),x['frames']*2*x['channels'])
                self.assertEqual(sha(p/'a'/x['file']),x['sha256'])
            with wave.open(str(p/'a/omni/synthetic-b.wav'),'rb') as w:
                w.setpos(20*16000);self.assertEqual(w.readframes(16000),bytes(32000))
            with self.assertRaises(FileExistsError):generate(p/'a')
if __name__=='__main__':unittest.main()
