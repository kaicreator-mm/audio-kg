import unittest,random
from reference_metrics import clips,normalize,text_score,paired_text_scores,harmonic_scores
class Test(unittest.TestCase):
 def test_time_grid(self):
  for n in (80000,201547,248248):
   c=clips(n);self.assertEqual(len(c),4)
   for i,(a,b) in enumerate(c):self.assertEqual(b-a,20000);self.assertTrue(i*n//4<=a<b<=(i+1)*n//4)
  for n in (79999,80.0,True):
   with self.assertRaises(ValueError):clips(n)
 def test_text_edits(self):
  for a,b,expected in [('abc','axc',(1,1,0,0)),('abc','ac',(1,0,1,0)),('ab','abc',(1,0,0,1)),('abc','abc',(0,0,0,0)),('abc','',(3,0,3,0))]:
   r=text_score(a,b);self.assertEqual(tuple(r[k] for k in ('edits','substitutions','deletions','insertions')),expected)
 def test_normalization_and_empty(self):
  self.assertEqual(normalize('e\u0301, မြန်မာ။'),'éမြန်မာ')
  self.assertEqual(text_score('e\u0301,','é')['cer'],0)
  self.assertIsNone(text_score('','test')['cer']);self.assertTrue(text_score('','test')['empty_reference_nonempty_prediction'])
  self.assertFalse(text_score('',' , ')['empty_reference_nonempty_prediction'])
 def test_distance_matches_simple_oracle(self):
  def lev(a,b):
   d=[[i+j for j in range(len(b)+1)] for i in range(len(a)+1)]
   for i,c in enumerate(a,1):
    for j,e in enumerate(b,1):d[i][j]=min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+(c!=e))
   return d[-1][-1]
  rng=random.Random(123)
  for _ in range(200):
   a=''.join(rng.choices('abc',k=rng.randrange(1,9)));b=''.join(rng.choices('abc',k=rng.randrange(9)))
   r=text_score(a,b);self.assertEqual(r['edits'],lev(a,b));self.assertEqual(r['edits'],sum(r[k] for k in ('substitutions','deletions','insertions')))
 def test_pairing_and_empty(self):
  p=[{'unit':'one','reference':'abc','predictions':{'whisper':'abc','omni':'axc'}},{'unit':'two','reference':'','predictions':{'whisper':'hallucination','omni':''}}]
  r=paired_text_scores(p);self.assertEqual(r['scores']['whisper']['micro_cer'],0);self.assertEqual(r['scores']['whisper']['nonempty_on_empty_units'],1);self.assertEqual(r['scores']['omni']['micro_cer'],1/3)
  for bad in [p+p,[{'unit':'one','reference':'x','predictions':{'whisper':'x'}}]]:
   with self.assertRaises(ValueError):paired_text_scores(bad)
 def test_harmony(self):
  labels=[f'{i}:{k}' for i in range(12) for k in ('maj','min')]
  ref=[dict(start_ms=i*2000,end_ms=(i+1)*2000,state=s,label='0:maj' if s=='TRIAD' else None) for i,s in enumerate(['TRIAD','TRIAD','TRIAD','NO_CHORD','OUTSIDE_VOCAB','AMBIGUOUS','NOT_APPLICABLE'])]
  win=[dict(start_ms=i*2000,end_ms=(i+1)*2000,label=l) for i,l in enumerate(['0:maj','1:maj',None,'0:maj',None,'0:maj','0:maj'])]
  r=harmonic_scores(ref,win,14000,labels);self.assertEqual(r['triad_accuracy_including_abstention'],1/3);self.assertEqual(r['triad_coverage'],2/3);self.assertEqual(r['triad_accuracy_when_labeled'],.5);self.assertEqual(r['label_precision_including_negative_windows'],1/3);self.assertEqual(r['negative_false_label_rate'],.5)
  self.assertEqual(r['counts']['excluded_ambiguous'],1);self.assertEqual(r['counts']['excluded_not_applicable'],1)
 def test_crossing_and_validation(self):
  labels=[f'{i}:{k}' for i in range(12) for k in ('maj','min')]
  ref=[dict(start_ms=0,end_ms=1000,state='TRIAD',label='0:maj'),dict(start_ms=1000,end_ms=2000,state='TRIAD',label='1:maj')]
  r=harmonic_scores(ref,[dict(start_ms=500,end_ms=1500,label='0:maj')],2000,labels);self.assertEqual(r['counts']['excluded_unbound_or_crossing'],1);self.assertIsNone(r['triad_coverage'])
  for bad in [[dict(start_ms=0,end_ms=1001,label='bogus')],[dict(start_ms=0,end_ms=1001,label=None),dict(start_ms=1000,end_ms=2000,label=None)]]:
   with self.assertRaises(ValueError):harmonic_scores(ref,bad,2000,labels)
if __name__=='__main__':unittest.main()
