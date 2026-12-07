"""Focused canonical waveform staging contract, no music or alignment claim."""
import copy,json,unittest
import sap_v2_contract as c
import p08_staged_output as p08
class WaveRows(unittest.TestCase):
    def fixture(self):
        clock=dict(frame_count=44100,sample_rate_hz=44100,source_channels=2)
        source="a"*64
        assets={k:dict(role="stem_"+k,sha256="b"*64,bytes=176444,source_interval=[0,44100],status="PARTIAL",
            waveform=dict(sample_rate_hz=44100,frame_count=44100,channels=2,encoding="PCM_S16",mapping="NATIVE_GEOMETRY_ONLY")) for k in ("vocals","bass","drums","other")}
        z=dict(format="audio-kg-v2-local-stem-assets/1",source_sha256=source,clock=clock,acceptedClaims=0,binding_sha256="c"*64,assets=assets)
        p=dict(source_sha256=source,clock=clock,observations=[dict(role="stem_"+k,status="PARTIAL",payload_sha256="d"*64,receipt_sha256="e"*64) for k in assets])
        return p,z
    def test_wave_path_and_unqualified_mapping(self):
        p,z=self.fixture();rows=p08.stem_rows(p,{"d"*64:c.canonical(z)})
        self.assertEqual(len(rows),4)
        for k,v in rows.items():
            self.assertEqual(v["path"],"audio/"+k.removeprefix("stem_")+".wav")
            self.assertEqual(v["waveform"]["mapping"],"UNKNOWN")
            self.assertEqual(v["waveform"]["track"],k.removeprefix("stem_"))
    def test_wrong_source_mapping_and_duplicate(self):
        p,z=self.fixture()
        for key,value in (("source_sha256","f"*64),("acceptedClaims",1)):
            m=dict(z,**{key:value})
            with self.assertRaises(ValueError):p08.stem_rows(p,{"d"*64:c.canonical(m)})
        m=copy.deepcopy(z);m["assets"]["vocals"]["waveform"]["mapping"]="ALIGNED_FULL"
        with self.assertRaises(ValueError):p08.stem_rows(p,{"d"*64:c.canonical(m)})
        p["observations"].append(p["observations"][0])
        with self.assertRaises(ValueError):p08.stem_rows(p,{"d"*64:c.canonical(z)})
    def test_legacy_evidence_only(self):
        p,z=self.fixture();self.assertEqual(p08.stem_rows(p,{"d"*64:c.canonical(dict(format="legacy"))}),{})
if __name__=="__main__":unittest.main()
