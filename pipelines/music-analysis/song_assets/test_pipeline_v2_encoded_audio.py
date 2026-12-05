import hashlib,io,json,pathlib,tempfile,unittest,wave
import numpy as np
import soundfile as sf
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_encoded_audio as enc
import sap_v2_contract as c

class EncodedAudio(unittest.TestCase):
    def test_local_encoding_and_request_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/"source.wav"
            x=.1*np.sin(2*np.pi*440*np.arange(16000)/16000)
            sf.write(path,x,16000,subtype="PCM_16")
            source=p.source_identity(path,hashlib.sha256(path.read_bytes()).hexdigest(),"fixture",{})
            raw,pcm=prep.prepare(path,source,authorize=lambda _:True)
            h=hashlib.sha256(raw).hexdigest();intent="a"*64
            auth=dict(authorize_local=lambda _:True,verify_intent=lambda i,s,a:(i,s,a)==(intent,source,h),max_bytes=32044)
            audio,mapping,snapshot=enc.make(raw,pcm,h,source,intent,123,8123,**auth)
            sh=hashlib.sha256(snapshot).hexdigest()
            obj=enc.verify(audio,mapping,snapshot,sh,raw,pcm,h,source,intent,**auth)
            self.assertEqual(obj["audio"]["start_frame"],123)
            self.assertEqual(obj["audio"]["end_frame"],8123)
            self.assertEqual(json.loads(mapping)["encoded_frame_count"],8000)
            self.assertEqual(obj["audio"]["bytes"],16044)
            with wave.open(io.BytesIO(audio),"rb") as f:
                self.assertEqual(f.getnframes(),8000)
                np.testing.assert_array_equal(np.frombuffer(f.readframes(8000),dtype="<i2"),np.rint(pcm[123:8123,0]*32768).astype("<i2"))
            with self.assertRaisesRegex(ValueError,"encoded audio drift"):
                enc.verify(audio[:-1]+bytes([audio[-1]^1]),mapping,snapshot,sh,raw,pcm,h,source,intent,**auth)
            with self.assertRaisesRegex(ValueError,"encoding local authority"):
                enc.verify(audio,mapping,snapshot,sh,raw,pcm,h,source,intent,**dict(auth,authorize_local=lambda _:False))
            limits=dict(audio_bytes=32044,audio_frames=16000,response_bytes=65536,calls=1,timeout_seconds=60)
            def req(resolver):
                return c.request(snapshot,"b"*64,"fixture-route","c"*64,"d"*64,["lyrics","semantic"],limits,"e"*64,resolver)
            with self.assertRaisesRegex(ValueError,"external scope unresolved"):req(lambda *a:False)
            self.assertEqual(json.loads(req(lambda s,u,k,a,r:s==source["content_sha256"] and u=="external_processing" and a==obj["audio"] and r=="fixture-route"))["snapshot_sha256"],sh)
if __name__=="__main__":unittest.main()
