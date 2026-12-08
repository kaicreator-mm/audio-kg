import hashlib,json,pathlib,tempfile,unittest
from unittest.mock import patch
import numpy as np
import soundfile as sf
import pipeline_v2_prepare as prep
import pipeline_v2_intent as intent
import sap_v2_contract as c

class Retained(unittest.TestCase):
    def test_actual_same_input_no_redecode(self):
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/"control.wav";rate=16000;t=np.arange(2*rate)/rate
            sf.write(f,np.stack((.2*np.sin(2*np.pi*330*t),.1*np.sin(2*np.pi*440*t)),axis=1),rate,subtype="PCM_16")
            src=intent.source_identity(f,hashlib.sha256(f.read_bytes()).hexdigest(),"synthetic-retained",{})
            raw,pcm=prep.prepare(f,src,authorize=lambda _:True)
            native=json.loads(raw)["native"];pin=hashlib.sha256(c.canonical(native)).hexdigest()
            def auth(r,h,s):return r==native and h==pin and s==src
            # Actual numerical measurements from PCM; constructor must not run.
            with patch.object(prep.NativeClock,"__init__",side_effect=AssertionError("unexpected source re-decode")):
                args=(f,src,native,pcm,pin)
                retained,restored=prep.prepare_retained(*args,authorize=lambda _:True,authorize_receipt=auth)
                self.assertEqual(raw,retained);np.testing.assert_array_equal(pcm,restored)
                self.assertEqual(prep.verify_pcm(retained,restored,hashlib.sha256(retained).hexdigest(),src),json.loads(raw))
                for kw in (dict(authorize=lambda _:False,authorize_receipt=auth),
                           dict(authorize=lambda _:True,authorize_receipt=lambda *a:False),
                           dict(authorize=lambda _:True,authorize_receipt=auth,duration="long-360")):
                    with self.assertRaises(ValueError):prep.prepare_retained(*args,**kw)
                bad=pcm.copy();bad[0,0]+=.1
                with self.assertRaises(ValueError):prep.prepare_retained(f,src,native,bad,pin,authorize=lambda _:True,authorize_receipt=auth)
                with self.assertRaises(ValueError):prep.prepare_retained(f,src,native,pcm,"0"*64,authorize=lambda _:True,authorize_receipt=auth)

if __name__=="__main__":unittest.main(verbosity=2)
