import unittest
from d04_adaptation_readiness import note_summary,bounds
def note(m,a,b,id):
 return dict(value=dict(midi=m),start_frame=a,end_frame=b,id=id,track="vocals",state="CANDIDATE")
class Tests(unittest.TestCase):
 def test_duration_weighted(self):
  z=note_summary([note(50,0,90,"a"),note(70,90,100,"b")],100)
  self.assertEqual((z["duration_weighted_midi_p05"],z["duration_weighted_midi_p95"]),(50,70))
  self.assertEqual(z["witness_event_id"],"b")
 def test_empty(self):self.assertIsNone(note_summary([],100))
 def test_invalid(self):
  for x in (note(128,0,1,"a"),note(50,0,101,"a"),dict(note(50,0,1,"a"),state="MEASURED")):
   with self.assertRaises(ValueError):note_summary([x],100)
 def test_bounds(self):
  self.assertFalse(bounds([0,0],100));self.assertFalse(bounds([True,2],100));self.assertTrue(bounds([0,100],100))
