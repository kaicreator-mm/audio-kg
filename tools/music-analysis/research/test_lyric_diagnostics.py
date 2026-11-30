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
    def test_dual(self):
        self.assertEqual(compare([seg(0,20,'စာ')],[seg(0,20,'abc')],20)['dual_choice'],'omni')
if __name__=='__main__':unittest.main()
