import unittest
from lyric_diagnostics import derive,compare
def seg(a,b,t):return dict(start=a,end=b,text=t)
class Test(unittest.TestCase):
    def test_union_repetition(self):
        x=derive([seg(0,10,'စာ'),seg(5,15,'စာ'),seg(15,20,'')],20)
        self.assertEqual(x['nonempty_span_s'],15)
        self.assertEqual(x['repeated_segments'],1)
        self.assertEqual(x['target_chars'],x['letter_marks'])
        self.assertEqual(compare([seg(0,10,'စာ'),seg(5,15,'စာ')],None,20)['route'],'COMPARE_FALLBACK')
    def test_bounds_no_clip(self):
        for s in ([seg(0,21,'စာ')],[seg(4,5,'a'),seg(3,6,'b')],[seg(0,float('nan'),'x')]):
            with self.assertRaises(ValueError):derive(s,20)
    def test_punctuation(self):
        self.assertEqual(compare([seg(0,20,'။')],None,20)['route'],'VOCAL_REVIEW_AND_COMPARE')
    def test_reviewer_punctuation_coverage(self):
        x=[seg(0,.1,'စာ'),seg(.1,20,'။')]
        d=derive(x,20)
        self.assertAlmostEqual(d['nonempty_span_s'],.1)
        self.assertEqual(d['nonempty_segments'],1)
        self.assertEqual(compare(x,None,20)['route'],'COMPARE_FALLBACK')
    def test_symbols_digits_zero_duration_excluded(self):
        x=[seg(0,0,'စာ'),seg(0,5,'★♪'),seg(5,10,'123 ၁၂၃'),seg(10,20,' ။ ')]
        d=derive(x,20)
        self.assertEqual((d['text'],d['letter_marks'],d['nonempty_span_s'],d['nonempty_segments']),('',0,0,0))
        self.assertEqual(compare(x,None,20)['route'],'VOCAL_REVIEW_AND_COMPARE')
    def test_noise_does_not_dilute_repetition(self):
        x=[seg(0,8,'စာ။'),seg(8,16,' စာ! ★'),seg(16,17,'♪'),seg(17,18,'။'),seg(18,19,'123'),seg(19,20,' ')]
        d=derive(x,20)
        self.assertEqual((d['nonempty_span_s'],d['nonempty_segments'],d['repeated_segments']),(16,2,1))
        self.assertEqual(compare(x,None,20)['route'],'COMPARE_FALLBACK')
    def test_exact_boundary_and_mixed_segment(self):
        x=[seg(0,13,'စာ ။ ★'),seg(13,20,'♪')]
        self.assertEqual(derive(x,20)['nonempty_span_s'],13)
        self.assertEqual(compare(x,None,20)['route'],'OMNI_ONLY_CANDIDATE')
        x[0]['end']=12.999
        self.assertEqual(compare(x,None,20)['route'],'COMPARE_FALLBACK')
    def test_dual_ranking_excludes_punctuation_span(self):
        a=[seg(0,.1,'စာ'),seg(.1,20,'။')]
        b=[seg(0,13,'စာ')]
        self.assertEqual(compare(a,b,20)['dual_choice'],'whisper')
        self.assertEqual(compare(a,b,20)['conditional_choice'],'whisper')
    def test_raw_budget_even_when_ineligible(self):
        with self.assertRaises(ValueError):derive([seg(0,1,'。'*20000),seg(1,2,'★')],20)
    def test_dual(self):
        self.assertEqual(compare([seg(0,20,'စာ')],[seg(0,20,'abc')],20)['dual_choice'],'omni')
if __name__=='__main__':unittest.main()
