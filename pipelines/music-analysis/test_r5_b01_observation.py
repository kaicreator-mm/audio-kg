import unittest, hashlib, json
from unittest.mock import patch
import numpy as np
from music_algorithms.r5_b01_observation import build_defect_map

class B01(unittest.TestCase):
    def runmap(self,x,rate=44100):
        return build_defect_map(x,rate,source_binding={"raw_sha256":"a"*64,"receipt_sha256":"b"*64},
                                clock_id="c"*64,expected_pcm_sha256=hashlib.sha256(x.tobytes()).hexdigest())
    def tone(self,rate=44100,seconds=3):
        t=np.arange(rate*seconds)/rate
        return np.repeat((.2*np.sin(2*np.pi*440*t))[:,None],2,axis=1).astype("<f4")
    def test_clean_no_false_defect(self):
        x=self.tone(); d=self.runmap(x)
        self.assertFalse(any(e["family"] in ("DECODED_OVERUNITY","HIGH_LEVEL_PLATEAU","TRANSIENT_OUTLIER","LOCAL_LOW_ENERGY") for e in d["events"]))
        self.assertTrue(all(e["status"] in ("OBSERVED","UNKNOWN") and e["protection"]=="UNKNOWN" for e in d["events"]))
        self.assertFalse(d["execution_authority"]); json.dumps(d,allow_nan=False)
    def test_overunity_plateau_and_native_support(self):
        x=self.tone(); x[44098:44104,0]=1.1; d=self.runmap(x)
        es=[e for e in d["events"] if e["family"]=="DECODED_OVERUNITY"]
        self.assertEqual(sum(e["measured_feature"]["count"] for e in es),6)
        self.assertTrue(all(e["channel"]==0 and e["source"]==d["source"] for e in es))
        self.assertTrue(any(e["family"]=="HIGH_LEVEL_PLATEAU" and e["support"]==[44098,44104] for e in d["events"]))
    def test_local_silence_not_drop_out_label(self):
        x=self.tone(); x[44100:88200,1]=0; d=self.runmap(x)
        self.assertTrue(any(e["family"]=="LOCAL_LOW_ENERGY" and e["channel"]==1 and e["support"]==[44100,88200] for e in d["events"]))
        self.assertFalse(any(e["status"]=="CONFIRMED" for e in d["events"]))
    def test_stable_offset_and_slow_ambiguity(self):
        x=self.tone(seconds=12); x[:,0]+=.02; d=self.runmap(x)
        self.assertTrue(any(e["family"]=="STABLE_OFFSET" and e["channel"]==0 for e in d["events"]))
        self.assertFalse(any(e["family"]=="STABLE_OFFSET" and e["channel"]==1 for e in d["events"]))
    def test_48k_and_repeat_identity(self):
        x=self.tone(48000); a=self.runmap(x,48000); b=self.runmap(x,48000)
        self.assertEqual([e["id"] for e in a["events"]],[e["id"] for e in b["events"]])
    def test_bad_pcm_rejected(self):
        x=self.tone()
        with self.assertRaisesRegex(ValueError,"PCM_MISMATCH"):
            build_defect_map(x,44100,source_binding={"raw_sha256":"a"*64,"receipt_sha256":"b"*64},clock_id="c"*64,expected_pcm_sha256="0"*64)
    def test_missing_meter_unknown(self):
        with patch("music_algorithms.r5_b01_observation.measure",side_effect=ValueError("missing")):
            d=self.runmap(self.tone())
        self.assertTrue(any(e["family"]=="HEADROOM" and e["status"]=="UNKNOWN" for e in d["events"]))
    def test_nonfinite_rejected(self):
        x=self.tone();x[0,0]=np.nan
        with self.assertRaises(ValueError): self.runmap(x)

if __name__=="__main__": unittest.main()
