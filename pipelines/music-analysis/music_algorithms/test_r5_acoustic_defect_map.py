"""Deterministic synthetic controls; not actual song qualification."""
import hashlib
import unittest
from unittest.mock import patch
import numpy as np
from music_algorithms.r5_acoustic_defect_map import defect_map
def tone(seconds=1, rate=48000):
    t=np.arange(seconds*rate)/rate
    return np.stack([.2*np.sin(2*np.pi*440*t),.15*np.sin(2*np.pi*660*t)],axis=1).astype("<f4")
def run(x,rate=48000):
    return defect_map(x,rate,expected_pcm_sha256=hashlib.sha256(x.tobytes()).hexdigest(),clock_id="fixture")
class Controls(unittest.TestCase):
    def test_clean_negative_and_determinism(self):
        x=tone(); a=run(x); b=run(x)
        self.assertEqual(a,b)
        self.assertFalse(set(e["family"] for e in a["events"]) & {"decoded_overunity","plateau","dropout_candidate","transient","true_peak"})
        self.assertFalse(a["edit_eligible"])
    def test_overunity_plateau(self):
        x=tone();x[1000:1010,0]=1.2
        a=run(x)
        self.assertTrue({"decoded_overunity","plateau","true_peak"}<=set(e["family"] for e in a["events"]))
        self.assertTrue(all(e["status"]!="CONFIRMED" for e in a["events"]))
    def test_dropout_and_edge_negative(self):
        x=tone();x[0:3840]=0;x[19200:23040]=0
        e=[e for e in run(x)["events"] if e["family"]=="dropout_candidate"]
        self.assertEqual([v["support"] for v in e],[[19200,23040]])
    def test_dc(self):
        x=tone(12);x[:,0]+=.02
        e=[e for e in run(x)["events"] if e["family"]=="dc"]
        self.assertEqual([v["channel"] for v in e],[0])
    def test_44100_and_immutability(self):
        x=tone(rate=44100); raw=x.tobytes();a=run(x,44100)
        self.assertEqual(x.tobytes(),raw); self.assertEqual(a["geometry"]["rate"],44100)
    def test_wrong_binding(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_OR_CLOCK"):
            defect_map(tone(),48000,expected_pcm_sha256="bad",clock_id="fixture")
    def test_meter_missing(self):
        with patch("music_algorithms.r5_acoustic_defect_map.measure",side_effect=ValueError("missing")):
            a=run(tone())
        self.assertTrue(any(e["family"]=="true_peak" and e["status"]=="UNKNOWN" for e in a["events"]))
if __name__=="__main__": unittest.main()
