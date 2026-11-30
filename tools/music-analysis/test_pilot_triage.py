import unittest,copy
from pilot_triage import route,summarize,parse
def asr(s=2,n=2,letters=10,my=0,repeats=0):
 return dict(segments=s,nonempty_segments=n,letter_mark_codepoints=letters,script_counts={'MYANMAR':my,'OTHER_OR_INHERITED':letters-my},repeated_normalized_segments=repeats,association_segments_with_pitch=0,reference_status='NO_PAIRED_REFERENCE',cer=None,acceptedClaims=0)
def pair():return {'whisper':asr(repeats=1),'omni':asr(my=9)}
class Test(unittest.TestCase):
 def test_priority(self):
  r=route(pair(),{'windows':10,'unknown_reasons':{'both':8}},10,1)
  self.assertEqual(set(r['review_queues']),{'COMPARE_OMNI_FIRST_ON_PAIRED_REFERENCE','REVIEW_WHISPER_REPETITION','BENCHMARK_HARMONY_HIGH_UNKNOWN'})
 def test_empty_not_voice_label(self):
  r=route({'whisper':asr(),'omni':asr(n=0,letters=0)},dict(windows=0,unknown_reasons={}),0,0)
  self.assertEqual(r['review_queues'],['REVIEW_VOCAL_PRESENCE_INDEPENDENTLY']);self.assertTrue(r['reference_required'])
 def test_abstention(self):
  p=pair();p['whisper']['decoder_abstention']=dict(policy='whisper-duration-abstention/1',raw_segment_count=3,rejected_segment_count=1,reasons={'DECODER_TIME_OUTSIDE_SOURCE_BOUND':1})
  self.assertIn('REVIEW_WHISPER_ABSTENTION',route(p,dict(windows=1,unknown_reasons={}),1,0)['review_queues'])
  p['whisper']['decoder_abstention']['raw_segment_count']=8
  with self.assertRaises(ValueError):route(p,dict(windows=1,unknown_reasons={}),1,0)
 def test_invalid(self):
  for mut in (lambda p:p['omni'].update(cer=.1),lambda p:p['omni'].update(segments=0),lambda p:p['omni'].update(script_counts={'MYANMAR':100})):
   p=pair();mut(p)
   with self.assertRaises(ValueError):route(p,dict(windows=1,unknown_reasons={}),1,0)
  with self.assertRaises(ValueError):route(pair(),dict(windows=1,unknown_reasons={'both':2}),1,0)
  with self.assertRaises(ValueError):route(pair(),dict(windows=1,unknown_reasons={}),0,1)
 def test_cohort_and_bindings(self):
  h='a'*64;c='b'*64;hi='c'*64;sha='d'*64;plan='e'*64
  common=dict(plan=plan,selected_sources=1,unique_contents=1,acceptedClaims=0)
  a=common|dict(format='private-asr-candidate-diagnostic/1',language='my',records=[dict(content_sha=h,context_identity=c,duration_s=3,backends=pair())])
  b=common|dict(format='completed-plan-aggregate/1',diagnostics=[dict(content_sha=h,windows=2,unknown_reasons={'both':1})],bindings=[dict(content_sha=h,context_identity=c,harmony_identity=hi,payload_sha256=sha)],chord_windows=2,unknown_windows=1,identified_candidate_windows=1)
  m={h:dict(context_identity=c,harmony_identity=hi,harmony_sha256=sha,duration_s=3,frames=5,notes=1)}
  self.assertEqual(summarize(a,b,m,plan,1)['summary']['tracks'],1)
  for q in (dict(m[h],context_identity=hi),dict(m[h],duration_s=4),dict(m[h],harmony_sha256=c)):
   with self.assertRaises(ValueError):summarize(a,b,{h:q},plan,1)
  with self.assertRaises(ValueError):summarize(a,b|{'unknown_windows':0},m,plan,1)
 def test_strict_json(self):
  for raw in ('{"x":1,"x":2}','{"x":NaN}'):
   with self.assertRaises(ValueError):parse(raw)
if __name__=='__main__':unittest.main()
