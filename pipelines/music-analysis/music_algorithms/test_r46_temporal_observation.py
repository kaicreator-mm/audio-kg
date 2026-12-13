import unittest
import numpy as np
from .r46_temporal_observation import observe_temporal
from .r46_vocal_observation import digest

def fixture(irregular=False,shared=False):
    n=144000
    v=np.zeros(n,dtype="<f4");o=np.zeros_like(v)
    for a,b,h in ((4800,24000,220),(30000,49200,250),(72000,96000,220),(103200,122400,250)):
        t=np.arange(b-a)/48000
        v[a:b]=(.24*np.sin(2*np.pi*h*t)).astype("<f4")
    pulses=[4800,28800,52800,76800,100800,124800]
    if irregular:pulses[2]+=6500
    for a in pulses:
        t=np.arange(480)/48000
        o[a:a+480]=(.2*np.sin(2*np.pi*1100*t)).astype("<f4")
    if shared:o+=v*.7
    m=(v+o).astype("<f4")
    return m,v,o

class TemporalTest(unittest.TestCase):
    def call(self,m,v,o,**kw):
        args=dict(clock_id="native",expected_hashes=[digest(x) for x in (m,v,o)],generated_dev=True)
        args.update(kw)
        return observe_temporal(m,v,o,**args)
    def test_regular(self):
        r=self.call(*fixture())
        self.assertEqual(r["state"],"OBSERVATION",r)
        self.assertEqual(r["beat"]["state"],"PULSE_CANDIDATE",r["beat"])
        self.assertAlmostEqual(r["beat"]["bpm"],120)
        self.assertEqual(r["beat"]["samples"],[4800,28800,52800,76800,100800,124800])
        self.assertEqual(r["phrase_activity_groups"],[[4800,49200],[72000,122400]])
        self.assertEqual(len(r["note_candidates"]),4)
        self.assertTrue(all(q["state"]=="SINGLE_NOTE_CANDIDATE" for q in r["note_candidates"]),r["note_candidates"])
        self.assertTrue(all(q["epoch_support"][0]<=q["epoch_samples"][0]<q["epoch_samples"][-1]<q["epoch_support"][1] for q in r["note_candidates"]))
        print("beats",r["beat"]["samples"],"epochs",[len(q["epoch_samples"]) for q in r["note_candidates"]])
    def test_irregular(self):
        r=self.call(*fixture(irregular=True))
        self.assertEqual(r["beat"]["state"],"UNKNOWN")
    def test_shared(self):
        r=self.call(*fixture(shared=True))
        self.assertTrue(all(q["state"]=="UNKNOWN" for q in r["note_candidates"]))
    def test_language(self):
        r=self.call(*fixture(),language="my")
        self.assertEqual(r["lyric_alignment"]["state"],"UNKNOWN")
        self.assertEqual(r["phoneme_alignment"]["state"],"UNKNOWN")
        self.assertEqual(r["language_protection"]["support"],[0,144000])
        self.assertFalse(r["execution_authority"])
    def test_no_scope(self):
        self.assertEqual(self.call(*fixture(),generated_dev=False)["reason"],"GENERATED_SCOPE_REQUIRED")
    def test_clock(self):
        self.assertEqual(self.call(*fixture(),clock_id="")["reason"],"CLOCK_REQUIRED")
    def test_silence_vocal(self):
        _,v,o=fixture();v=np.zeros_like(v)
        r=self.call(o,v,o)
        self.assertEqual(r["activity_spans"],[])
        self.assertEqual(r["note_candidates"],[])
if __name__=="__main__":
    unittest.main()
