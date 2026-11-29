import json,pathlib,sqlite3,tempfile,unittest
from unittest.mock import patch
import gpu_pipeline as g
class TestPilot(unittest.TestCase):
 def candidate(self):return {'language':'my','status':'UNVERIFIED_SINGING_ASR_CANDIDATE','segments':[{'start':0.,'end':1.,'text':'synthetic','avg_logprob':-.2,'no_speech_prob':.1,'compression_ratio':1.2}]}
 def test_valid_candidate(self):self.assertEqual(g.validate_transcript(self.candidate(),1.)['language'],'my')
 def test_bad_time(self):
  x=self.candidate();x['segments'][0]['end']=3
  with self.assertRaises(ValueError):g.validate_transcript(x,1.)
 def test_nonfinite(self):
  x=self.candidate();x['segments'][0]['avg_logprob']=float('nan')
  with self.assertRaises(ValueError):g.validate_transcript(x,1.)
 def test_probability(self):
  x=self.candidate();x['segments'][0]['no_speech_prob']=2
  with self.assertRaises(ValueError):g.validate_transcript(x,1.)
 def test_language(self):
  x=self.candidate();x['language']='en'
  with self.assertRaises(ValueError):g.validate_transcript(x,1.)
 def test_busy_fail_closed(self):
  with patch.object(g,'window',return_value=True),patch.object(g.shutil,'disk_usage',return_value=type('D',(),{'free':20*1024**3})()),patch.object(g,'idle',return_value=False):
   with self.assertRaisesRegex(RuntimeError,'GPU_BUSY'):g.guard(pathlib.Path('.'),'2026-11-30')
 def test_closed_window(self):
  with patch.object(g,'window',return_value=False):
   with self.assertRaisesRegex(RuntimeError,'WINDOW_CLOSED'):g.guard(pathlib.Path('.'),'2026-11-30')
 def test_sqlite_dedupe_identity(self):
  with tempfile.TemporaryDirectory() as d:
   c=g.connect(pathlib.Path(d)/'db');c.execute('INSERT INTO result VALUES(?,?,?,?)',('hash',g.PROFILE,'model1','{}'));self.assertEqual(g.get_result(c,'hash','model1'),('{}',));self.assertIsNone(g.get_result(c,'hash','model2'));c.close()
 def test_gpu_check_fails_unknown(self):
  with patch.object(g,'run',side_effect=OSError):self.assertFalse(g.idle())
if __name__=='__main__':unittest.main()
