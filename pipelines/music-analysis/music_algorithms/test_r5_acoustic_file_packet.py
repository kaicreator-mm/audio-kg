import hashlib,json,pathlib,tempfile,unittest,wave
import numpy as np
from music_algorithms.r5_acoustic_file_packet import observe_file,seal
def sha(x):return hashlib.sha256(x).hexdigest()
class Packet(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=pathlib.Path(self.tmp.name);self.audio=p/"synthetic.wav";self.receipt=p/"receipt.json"
        t=np.arange(44100)/44100;z=(4000*np.sin(2*np.pi*440*t)).astype("<i2")
        pcm=np.repeat(z[:,None],2,axis=1)
        with wave.open(str(self.audio),"wb") as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100);w.writeframes(pcm.tobytes())
        self.receipt.write_text('{"fixture":true}')
        self.e=dict(source_sha256=sha(self.audio.read_bytes()),pcm_sha256=sha((pcm.astype("<f4")/32768).tobytes()),
                    receipt_sha256=sha(self.receipt.read_bytes()),rate=44100,frames=44100,channels=2,role="G",stream="a:0")
    def test_native(self):
        r=observe_file(self.audio,self.receipt,self.e,authorize=lambda x:True)
        self.assertEqual(r["source"]["clock_id"],seal({k:v for k,v in self.e.items() if k!="receipt_sha256"}))
        self.assertFalse(r["edit_eligible"])
    def test_no_admission(self):
        with self.assertRaisesRegex(ValueError,"LIVE_ADMISSION_REQUIRED"):
            observe_file("missing","missing",self.e,authorize=lambda x:False)
    def test_receipt_drift(self):
        self.receipt.write_text("{}")
        with self.assertRaisesRegex(ValueError,"RAW_OR_RECEIPT_DRIFT"):
            observe_file(self.audio,self.receipt,self.e,authorize=lambda x:True)
    def test_pcm_drift(self):
        self.e["pcm_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"NATIVE_PCM_DRIFT"):
            observe_file(self.audio,self.receipt,self.e,authorize=lambda x:True)
    def test_clock_drift(self):
        self.e["clock_id"]="0"*64
        with self.assertRaisesRegex(ValueError,"CLOCK_DRIFT"):
            observe_file(self.audio,self.receipt,self.e,authorize=lambda x:True)
if __name__=="__main__":unittest.main()
