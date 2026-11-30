import hashlib,pathlib,shutil,tempfile,unittest,wave
from reference_clip_export import export,sha
H=lambda x:hashlib.sha256(x.encode()).hexdigest()
class Test(unittest.TestCase):
    def test_export_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);src=root/'synthetic.wav'
            with wave.open(str(src),'wb') as w:
                w.setparams((1,2,48000,48000*81,'NONE',''));w.writeframes(b'\0\0'*(48000*81))
            items=[{'source':str(src),'content_sha':sha(src),'units':[{'unit':H(str(i)),'start_ms':i*20000,'end_ms':(i+1)*20000} for i in range(4)]}]
            ffmpeg=pathlib.Path(shutil.which('ffmpeg')).resolve();ffprobe=pathlib.Path(shutil.which('ffprobe')).resolve()
            out=root/'blind'
            receipt=export(items,out,ffmpeg,ffprobe)
            self.assertEqual(receipt,sha(out/'clip-bytes.private.json'));self.assertEqual(len(list((out/'clips').glob('*.wav'))),4)
            with self.assertRaises(ValueError):export(items,out,ffmpeg,ffprobe)
            bad=[items[0]|{'content_sha':H('wrong')}]
            with self.assertRaises(ValueError):export(bad,root/'bad',ffmpeg,ffprobe)
            self.assertFalse((root/'bad').exists())
            bad=[items[0]|{'units':items[0]['units'][:3]+[dict(unit=H('3'),start_ms=61001,end_ms=81001)]}]
            with self.assertRaises(ValueError):export(bad,root/'short',ffmpeg,ffprobe)
            self.assertFalse((root/'short').exists())
if __name__=='__main__':unittest.main()
