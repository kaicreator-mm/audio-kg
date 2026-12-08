import json,unittest,numpy as np
import v02_d03_cpu_compare as d
class Paired(unittest.TestCase):
    def test_same_octave_abstain(self):
        a=[dict(valid=np.bool_(v),f0_hz=h) for v,h in [(True,440),(True,440),(False,None),(True,330)]]
        b=[dict(valid=np.bool_(v),f0_hz=h) for v,h in [(True,440),(True,220),(True,300),(False,None)]]
        self.assertEqual(json.loads(json.dumps(d.paired_pitch(a,b))),dict(paired_frames=4,mix_valid=3,estimated_vocal_valid=3,both_valid=2,within_50_cents=1,octave_disagreement=1))
    def test_invalid_geometry_and_pitch(self):
        with self.assertRaises(ValueError):d.paired_pitch([dict(valid=False)],[])
        with self.assertRaises(ValueError):d.paired_pitch([dict(valid=True,f0_hz=0)],[dict(valid=True,f0_hz=440)])
    def test_no_common_voicing(self):
        self.assertEqual(d.paired_pitch([dict(valid=False)],[dict(valid=True,f0_hz=440)])["both_valid"],0)
