import unittest
from reference_plan import clips,freeze,shadow
class Test(unittest.TestCase):
    def test_clip_strata(self):
        for n in (80000,80001,102608,600000):
            x=clips(n);self.assertEqual(len(x),4)
            for i,(a,b) in enumerate(x):
                self.assertTrue(i*n//4<=a<b<=(i+1)*n//4);self.assertEqual(b-a,20000)
        for n in (0,79999,600001,80000.0):
            with self.assertRaises(ValueError):clips(n)
    def test_blind(self):
        r={'content_sha':'a'*64,'duration_ms':100000,'source_plan':'b'*64,'partition':'dev'}
        p,q=freeze([r],b'x'*32);self.assertEqual(len(p),4);self.assertEqual({v['unit'] for v in p},{v['unit'] for v in q})
        self.assertTrue(all(set(v)=={'unit','duration_ms','audio_status','reference_status'} for v in q))
        with self.assertRaises(ValueError):freeze([r,r],b'x'*32)
    def test_shadow(self):
        d={'nonempty_segments':4,'letter_mark_codepoints':100,'script_counts':{'MYANMAR':90},'nonempty_span_union_seconds':90,'repeated_normalized_segments':0}
        f=lambda x:shadow({'duration_s':100,'backends':{'omni':d|x}})
        self.assertEqual(f({}),'OMNI_ONLY_EXPERIMENT_CANDIDATE')
        self.assertEqual(f({'script_counts':{'MYANMAR':50}}),'FALLBACK_COMPARISON_CANDIDATE')
        self.assertEqual(f({'nonempty_segments':0,'letter_mark_codepoints':0,'script_counts':{},'nonempty_span_union_seconds':0}),'INDEPENDENT_VOCAL_REVIEW_NO_SKIP')
        with self.assertRaises(ValueError):f({'nonempty_span_union_seconds':101})
if __name__=='__main__':unittest.main()
