import hashlib,json,pathlib,tempfile,unittest
from unittest.mock import patch
import numpy as np
import soundfile as sf
import unified
import pipeline_v2_intent as p
import pipeline_v2_prepare as prep
import pipeline_v2_prepare_stage as stage

class PrepareStage(unittest.TestCase):
    def test_actual_ledger_cache_and_current_authority(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);path=root/"source.wav"
            x=.1*np.sin(2*np.pi*440*np.arange(16000)/16000)
            sf.write(path,x,16000,subtype="PCM_16")
            source=p.source_identity(path,hashlib.sha256(path.read_bytes()).hexdigest(),"fixture",{})
            budget=dict(cpu_seconds=30,gpu_seconds=0,storage_bytes=1000000,provider_calls=0,provider_timeout_seconds=0)
            plan=p.draft(source,"analysis",budget,separation=False,semantic=False)
            raw=p.freeze(plan,{k:"1"*64 for k in plan["stages"]},{k:"2"*64 for k in plan["stages"]},
                         {"analysis":"3"*64},lambda *a:True,lambda *a:True)
            anchor=hashlib.sha256(raw).hexdigest()
            auth=dict(authorize_stage=lambda *a:True,authorize_source=lambda _:True)
            db=unified.open_db(root/"unified.sqlite")
            try:
                with patch.object(prep,"prepare",wraps=prep.prepare) as run:
                    first,payload=stage.execute(db,root,path,raw,anchor,**auth)
                    second,again=stage.execute(db,root,path,raw,anchor,**auth)
                    self.assertEqual((first,payload),(second,again));self.assertEqual(run.call_count,1)
                self.assertEqual(payload["prepared"]["clock"]["frame_count"],16000)
                self.assertEqual(payload["shared"]["pcm_sha256"],payload["snapshot"]["audio"]["sha256"])
                with self.assertRaisesRegex(ValueError,"prepare stage authority"):
                    stage.execute(db,root,path,raw,anchor,authorize_stage=lambda *a:False,authorize_source=lambda _:True)
                with self.assertRaisesRegex(ValueError,"prepare source authority"):
                    stage.execute(db,root,path,raw,anchor,authorize_stage=lambda *a:True,authorize_source=lambda _:False)
                artifact=root/(payload["shared"]["pcm_sha256"]+".f32le")
                artifact.unlink()
                with self.assertRaisesRegex(ValueError,"PCM artifact size"):
                    stage.execute(db,root,path,raw,anchor,**auth)
            finally:db.close()
if __name__=="__main__":unittest.main()
