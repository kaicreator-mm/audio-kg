import hashlib
import unittest
import numpy as np
from music_algorithms.r5_vocal_expression_map import vocal_map

def digest(x): return hashlib.sha256(x.tobytes()).hexdigest()
def pair(rate=48000,seconds=1.4,vibrato=False):
    t=np.arange(int(seconds*rate))/rate
    f=220*2**((35*np.sin(2*np.pi*5*t) if vibrato else np.zeros_like(t))/1200)
    z=.2*np.sin(2*np.pi*np.cumsum(f)/rate)
    w=.1*np.sin(2*np.pi*330*t)
    v=np.stack([z,z*.9],axis=1).astype("<f4")
    o=np.stack([w,w*.8],axis=1).astype("<f4")
    return (v+o).astype("<f4"),v,o
def run(m,v=None,o=None,rate=48000,**kw):
    return vocal_map(m,rate,clock_id="fixture",expected_mix_sha256=digest(m),vocal=v,other=o,
                     expected_stem_hashes=None if v is None or o is None else [digest(v),digest(o)],**kw)
class Controls(unittest.TestCase):
    def test_mixed_only(self):
        m,v,o=pair();r=run(m)
        self.assertEqual(r["reason"],"MIXED_ONLY");self.assertFalse(r["pitch_frames"])
    def test_straight_tone_negative(self):
        m,v,o=pair();r=run(m,v,o)
        self.assertEqual(r["state"],"OBSERVATION")
        f=[p["f0_hz"] for p in r["pitch_frames"] if p["f0_hz"] is not None]
        self.assertGreater(len(f),50);self.assertAlmostEqual(np.median(f),220,delta=3)
        self.assertFalse(any(e["family"]=="vibrato" and e["status"]=="OBSERVED" for e in r["events"]))
        self.assertFalse(r["edit_eligible"])
    def test_vibrato(self):
        m,v,o=pair(vibrato=True,seconds=2);r=run(m,v,o)
        e=[e for e in r["events"] if e["family"]=="vibrato" and e["status"]=="OBSERVED"]
        self.assertTrue(e);self.assertAlmostEqual(e[0]["feature"]["rate_hz"],5,delta=1)
    def test_shared_periodicity(self):
        _,v,_=pair(seconds=.4);o=v.copy();m=v+o
        r=run(m,v,o);self.assertTrue(all(p["f0_hz"] is None for p in r["pitch_frames"]))
        self.assertTrue(any(p["state"]=="AMBIGUOUS_SHARED_PERIODICITY" for p in r["pitch_frames"]))
    def test_reconstruction_fail(self):
        m,v,o=pair(seconds=.4);r=run(m,v,o*.3)
        self.assertEqual(r["reason"],"MIXTURE_RESIDUAL")
    def test_native_44100(self):
        m,v,o=pair(rate=44100,seconds=.4);raw=m.tobytes();r=run(m,v,o,44100)
        f=[p["f0_hz"] for p in r["pitch_frames"] if p["f0_hz"] is not None]
        self.assertTrue(f);self.assertAlmostEqual(np.median(f),220,delta=3)
        self.assertEqual(r["pitch_frames"][0]["support"],[0,1764]);self.assertEqual(m.tobytes(),raw)
    def test_reference(self):
        m,v,o=pair(seconds=.4);r=run(m,v,o,reference_pair=[v,o],expected_reference_hashes=[digest(v),digest(o)])
        self.assertEqual(r["reference_metrics"]["vocal_si_sdr"]["state"],"PERFECT_SCALE_MATCH")
        self.assertFalse(r["edit_eligible"])
    def test_bad_hash(self):
        m,v,o=pair(seconds=.4)
        with self.assertRaisesRegex(ValueError,"SOURCE_OR_CLOCK"):
            vocal_map(m,48000,clock_id="fixture",expected_mix_sha256="bad")
if __name__=="__main__":unittest.main()
