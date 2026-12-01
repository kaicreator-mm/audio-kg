import pathlib,tempfile,unittest,wave,shutil
from demucs_resident import run_native,sha,STEMS,MODEL
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=pathlib.Path(self.t.name)
        self.tracks=[];self.calls=[];self.checks=0
        for i,n in enumerate(('synthetic-a','synthetic-b')):
            p=self.d/(n+'.wav')
            with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes(bytes([i+1,0,0,0])*44100)
            self.tracks.append({'path':str(p),'sha256':sha(p)})
    def verify(self):self.checks+=1
    def invoke(self,args):
        self.calls.append(args);out=pathlib.Path(args[args.index('-o')+1])
        for t in self.tracks:
            p=pathlib.Path(t['path']);d=out/MODEL/p.stem;d.mkdir(parents=True)
            for s in STEMS:shutil.copyfile(p,d/(s+'.wav'))
    def run_batch(self,invoke=None):return run_native(self.d,self.d/'out',self.tracks,self.verify,invoke or self.invoke)
    def test_one_native_call_four_stems(self):
        r=self.run_batch();self.assertEqual(len(self.calls),1);self.assertEqual(self.checks,2)
        self.assertEqual(self.calls[0][-2:],[t['path'] for t in self.tracks])
        self.assertEqual(self.calls[0][2:12],['-n',MODEL,'-d','cuda','--segment','5','--shifts','0','-j','0'])
        self.assertEqual(len(r['tracks']),2);self.assertEqual(set(r['tracks'][0]['stems']),set(STEMS))
    def test_missing_stem(self):
        def f(args):
            self.invoke(args);(self.d/'out'/MODEL/'synthetic-b'/'bass.wav').unlink()
        with self.assertRaises(ValueError):self.run_batch(f)
    def test_pin_drift(self):
        self.tracks[0]['sha256']='0'*64
        with self.assertRaises(ValueError):self.run_batch()
        self.assertEqual(self.calls,[])
    def test_output_length(self):
        def f(args):
            self.invoke(args);p=self.d/'out'/MODEL/'synthetic-b'/'bass.wav'
            with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,22050,'NONE',''));w.writeframes(bytes(88200))
        with self.assertRaises(ValueError):self.run_batch(f)
if __name__=='__main__':unittest.main()
