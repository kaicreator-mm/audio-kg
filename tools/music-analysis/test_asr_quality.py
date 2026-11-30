import unittest
from asr_quality import describe,coverage
def asr(texts,backend='whisper'):
 return {'time_kind':'decoder_segment_candidate' if backend=='whisper' else 'input_chunk_only','segments':[{'start':i*.5,'end':i*.5+1,'text':s,'avg_logprob':-.3,'no_speech_prob':.2,'compression_ratio':3.} for i,s in enumerate(texts)]}
def assoc():return {'status':'CHUNK_ASSOCIATION_ONLY','segments':[{'pitch_samples':2}]}
class Test(unittest.TestCase):
 def test_no_target(self):
  r=describe(asr(['hello','ภาษาไทย']),assoc(),'my',3,'whisper');self.assertEqual(r['target_script_fraction'],0);self.assertEqual(r['status'],'NO_TARGET_SCRIPT_EVIDENCE');self.assertIsNone(r['cer'])
 def test_target_is_not_accuracy(self):
  r=describe(asr(['မြန်မာ','abc']),assoc(),'my',3,'whisper');self.assertGreater(r['target_script_fraction'],0);self.assertLess(r['target_script_fraction'],1);self.assertEqual(r['status'],'TARGET_SCRIPT_PRESENT_REVIEW_REQUIRED');self.assertEqual(r['acceptedClaims'],0)
 def test_empty(self):
  r=describe(asr(['','  ']),assoc(),'my',3,'whisper');self.assertEqual(r['status'],'NO_NONEMPTY_TRANSCRIPT');self.assertIsNone(r['target_script_fraction']);self.assertEqual(r['nonempty_span_union_seconds'],0)
 def test_punctuation_not_letter_evidence(self):
  r=describe(asr(['၊။!?']),assoc(),'my',3,'whisper');self.assertEqual(r['status'],'NO_TARGET_SCRIPT_EVIDENCE');self.assertIsNone(r['target_script_fraction'])
 def test_repeats_and_union(self):
  r=describe(asr(['Hello',' hello ','HELLO']),assoc(),'en',2,'whisper');self.assertEqual((r['repeated_normalized_segments'],r['max_segment_repetitions'],r['nonempty_span_union_seconds']),(2,3,2));self.assertEqual(r['decoder_diagnostics']['compression_ratio_above_2_4'],3)
 def test_union_clamped(self):
  self.assertEqual(coverage([(0,2),(1,4),(5,6)],3),3)
 def test_omni_no_decoder_scores(self):
  r=describe(asr(['မြန်မာ'],'omni'),assoc(),'my',3,'omni');self.assertIsNone(r['decoder_diagnostics']);self.assertEqual(r['time_kind'],'input_chunk_only')
 def test_multilingual(self):
  for lang,s in [('zh','中文'),('ja','日本語かなカナ'),('en','ABC'),('my','မြန်မာ')]:
   self.assertEqual(describe(asr([s]),assoc(),lang,3,'whisper')['target_script_fraction'],1)
if __name__=='__main__':unittest.main()
