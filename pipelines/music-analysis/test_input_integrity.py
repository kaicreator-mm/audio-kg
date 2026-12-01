import pathlib,struct,tempfile,unittest,wave
from shared_pipeline.input_integrity import validate_wav
class Test(unittest.TestCase):
    def test_valid_and_truncated(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'x.wav'
            with wave.open(str(p),'wb') as w:w.setparams((1,2,16000,16000,'NONE',''));w.writeframes(bytes(32000))
            validate_wav(p);raw=p.read_bytes()
            p.write_bytes(raw[:-100])
            with self.assertRaises(ValueError):validate_wav(p)
            p.write_bytes(raw[:4]+struct.pack('<I',len(raw)-108)+raw[8:-100])
            with self.assertRaises(ValueError):validate_wav(p)
    def test_non_wav(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'x.wav';p.write_bytes(b'not a wav!!!')
            with self.assertRaises(ValueError):validate_wav(p)
if __name__=='__main__':unittest.main()
