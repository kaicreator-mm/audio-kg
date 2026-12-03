import unittest
from intake_gemini_web import lyric_compare,music_compare,workbench_triage
def lyric(p,t):return dict(provider=p,value=dict(state='TEXT',text=t) if t else dict(state='UNINTELLIGIBLE',text=None))
def music(p,rows):return dict(provider=p,value=dict(intervals=[dict(start_ms=a,end_ms=b,state=s,label=l) for a,b,s,l in rows]))
class T(unittest.TestCase):
 def test_text(self):
    r=lyric_compare([lyric('a','က ခ'),lyric('b','ကခ'),lyric('c','ခ')])
    self.assertTrue(r['any_text_agreement']);self.assertFalse(r['all_same_text']);self.assertEqual(len(r['pairs']),3)
 def test_abstention(self):
    r=lyric_compare([lyric('a',''),lyric('b',''),lyric('c','')])
    self.assertFalse(r['any_text_agreement']);self.assertFalse(r['all_same_text'])
 def test_music_four(self):
    cs=[music('a',[(0,20000,'TRIAD','C:maj')]),music('b',[(0,10000,'TRIAD','C:maj'),(10000,20000,'AMBIGUOUS',None)]),music('c',[(0,20000,'TRIAD','C:maj')]),music('gemini-web',[(0,5000,'TRIAD','C:maj'),(5000,20000,'TRIAD','D:min')])]
    r=music_compare(cs);self.assertEqual(r['ms'],{'ALL_SAME_TRIAD':5000,'DISAGREE_OR_PARTIAL':15000});self.assertEqual(r['pair_both_triad_ms']['a|gemini-web'],20000);self.assertEqual(r['pair_same_triad_ms']['a|gemini-web'],5000)
    t=workbench_triage(r);self.assertEqual(t['ms'],{'SAME_TRIAD':5000,'DISAGREE':15000});self.assertTrue(all(len(s['labels'])==4 for s in t['spans']))
 def test_no_triad_distinct_states(self):
    cs=[music('a',[(0,20000,'NO_CHORD',None)]),music('b',[(0,20000,'AMBIGUOUS',None)])]
    r=music_compare(cs);self.assertEqual(r['ms'],{'ALL_ABSTAIN':20000});self.assertEqual(r['provider_state_ms'],{'a:NO_CHORD':20000,'b:AMBIGUOUS':20000});self.assertEqual(r['pair_both_triad_ms'],{})
if __name__=='__main__':unittest.main()
