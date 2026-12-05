import hashlib
import pathlib
import tempfile
import unittest
import numpy as np
import soundfile as sf
import pipeline_v2_pcm as m
import pipeline_v2_prepare as prep
import pipeline_v2_intent as p

class PCM(unittest.TestCase):
    def test_actual_persistence_and_resample(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d); path=root/"source.wav"
            R=22050; N=33077; S=16000
            t=np.arange(N)/R
            sf.write(path,np.stack((.15*np.sin(2*np.pi*330*t),.1*np.sin(2*np.pi*440*t)),axis=1),R,subtype="PCM_16")
            source=p.source_identity(path,hashlib.sha256(path.read_bytes()).hexdigest(),"fixture",{})
            auth=lambda _:True
            raw,pcm=prep.prepare(path,source,authorize=auth); a=m.digest(raw)
            rec=m.persist(root,raw,pcm,a,source); h=m.digest(rec)
            self.assertEqual(rec,m.persist(root,raw,pcm,a,source))
            np.testing.assert_array_equal(m.restore(root,rec,h,raw,a,source,path,authorize=auth),pcm)
            with self.assertRaisesRegex(ValueError,"current source authority"):
                m.restore(root,rec,h,raw,a,source,path,authorize=lambda _:False)
            rr,out=m.resample(root,raw,pcm,a,source,S,authorize=auth)
            rh=m.digest(rr)
            self.assertEqual(out.shape,(round(N*S/R),2))
            x,xx=m.region(root,rr,rh,raw,a,source,path,0,12345,authorize=auth)
            y,yy=m.region(root,rr,rh,raw,a,source,path,12345,N,authorize=auth)
            self.assertEqual(xx["target_end_frame"],yy["target_start_frame"])
            np.testing.assert_array_equal(np.concatenate((x,y)),out)
            self.assertEqual(rr,m.resample(root,raw,pcm,a,source,S,authorize=auth)[0])
            with self.assertRaisesRegex(ValueError,"receipt anchor"):
                m.region(root,rr,"0"*64,raw,a,source,path,0,N,authorize=auth)
            import json
            q=json.loads(rr);f=root/(q["pcm_sha256"]+".f32le")
            with f.open("r+b") as s:
                s.seek(0);s.write(b"BAD!")
            with self.assertRaisesRegex(ValueError,"artifact bytes"):
                m.region(root,rr,rh,raw,a,source,path,0,N,authorize=auth)
            with self.assertRaisesRegex(ValueError,"existing PCM artifact drift"):
                m.resample(root,raw,pcm,a,source,S,authorize=auth)
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"source bytes"):
                m.restore(root,rec,h,raw,a,source,path,authorize=auth)

if __name__=="__main__":
    unittest.main()
