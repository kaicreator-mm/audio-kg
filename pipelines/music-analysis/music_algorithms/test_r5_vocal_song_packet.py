import hashlib
import unittest
from unittest.mock import patch
import numpy as np
from music_algorithms.r5_vocal_song_packet import observe_song
def sha(x):return hashlib.sha256(x.tobytes()).hexdigest()
def make(n,rate=48000):
    t=np.arange(n)/rate
    v=np.repeat((.2*np.sin(2*np.pi*220*t)).astype("<f4")[:,None],2,axis=1)
    o=np.repeat((.1*np.sin(2*np.pi*330*t)).astype("<f4")[:,None],2,axis=1)
    return v+o,v,o
def run(m,v=None,o=None,rate=48000):
    return observe_song(m,rate,expected_mix_sha256=sha(m),clock_id="song-clock",
                        vocal=v,other=o,expected_stem_hashes=[sha(v),sha(o)] if v is not None and o is not None else None)
class Packet(unittest.TestCase):
    def test_real_short(self):
        m,v,o=make(48000);r=run(m,v,o)
        self.assertEqual(r["state"],"OBSERVATION")
        self.assertEqual(r["chunks"][0]["native_support"],[0,48000])
        self.assertFalse(r["edit_eligible"])
    def test_boundary_and_lineage(self):
        n=30*44100+1;m,v,o=make(n,44100)
        def fake(x,rate,**kw):
            self.assertLessEqual(len(x),30*rate)
            self.assertGreaterEqual(len(x),rate//5)
            self.assertEqual(kw["expected_mix_sha256"],sha(x))
            return {"state":"OBSERVATION"}
        with patch("music_algorithms.r5_vocal_song_packet.vocal_map",side_effect=fake):
            r=run(m,v,o,44100)
        a,b=r["chunks"]
        self.assertEqual(a["native_support"],[0,n//2])
        self.assertEqual(b["native_support"],[n//2,n])
        self.assertEqual(b["local_to_native_offset"],n//2)
        self.assertNotEqual(a["child_clock_id"],b["child_clock_id"])
        self.assertEqual(r["coverage"]["accounted_frames"],n)
    def test_partial(self):
        m,v,o=make(30*48000+1)
        with patch("music_algorithms.r5_vocal_song_packet.vocal_map",side_effect=[{"state":"HOLD"},{"state":"OBSERVATION"}]):
            r=run(m,v,o)
        self.assertEqual(r["state"],"PARTIAL")
        self.assertEqual(r["coverage"]["held_chunks"],1)
    def test_mixed_only(self):
        m,_,_=make(48000)
        self.assertEqual(run(m)["reason"],"MIXED_ONLY")
if __name__=="__main__":unittest.main()
