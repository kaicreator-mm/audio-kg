import pathlib,unittest,tempfile
from unittest.mock import patch
import pipeline_v2_mix_features as mix
import sap_v2_contract as c
import sap
import p09_native_delivery as delivery

class Scope(unittest.TestCase):
    def test_whole_song_opt_in_and_bound(self):
        r=22050;n=40*r;clock=dict(sample_rate_hz=r,frame_count=n,source_channels=2)
        prepared=c.canonical(dict(clock=clock))
        b=c.canonical(dict(format="audio-kg-scoped-module-binding/1",scope="ADAPTATION_EVALUATION_ONLY",modules=[dict(capability=k,implementation=v) for k,v in mix.REQUIRED.items()]))
        h=sap.digest(b)
        args=(None,None,prepared,"a"*64,b"","b"*64,{},0,n,b,h)
        with patch.object(mix.pcm,"region",side_effect=RuntimeError("region reached")):
            with self.assertRaisesRegex(ValueError,"bounded native interval"):
                mix.analyze(*args,authorize_source=lambda _:True,authorize_adaptation=lambda *a:True)
            with self.assertRaisesRegex(RuntimeError,"region reached"):
                mix.analyze(*args,authorize_source=lambda _:True,authorize_adaptation=lambda *a:True,whole_song=True)
            partial=list(args);partial[7]=r
            with self.assertRaisesRegex(ValueError,"bounded native interval"):
                mix.analyze(*partial,authorize_source=lambda _:True,authorize_adaptation=lambda *a:True,whole_song=True)
            with self.assertRaisesRegex(ValueError,"adaptation authority"):
                mix.analyze(*args,authorize_source=lambda _:True,authorize_adaptation=lambda *a:False,whole_song=True)
    def test_retained_delivery_refuses_missing_authority(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"retained delivery receipt authority"):
                delivery.deliver_retained(pathlib.Path(d),None,{},None,None,{}, {},b"",b"",pathlib.Path(d),"a"*40,{},authorize_source=lambda _:True,verify_attempt=lambda *a:False)
