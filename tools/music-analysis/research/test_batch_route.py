import unittest
from batch_contract import Batch,sha
from lyric_route import route
H=lambda x:x*64
class Test(unittest.TestCase):
    def test_complete(self):
        a,b=b'a',b'b';m,c=H('a'),H('b')
        w=Batch(m,c,[{'id':H('c'),'input_sha256':sha(a)},{'id':H('d'),'input_sha256':sha(b)}])
        with self.assertRaises(ValueError):w.receipt()
        for i,d in [(H('c'),a),(H('d'),b)]:self.assertEqual(w.consume(i,d,m,c,lambda x:x+x)['output_sha256'],sha(d+d))
        self.assertEqual(len(w.receipt()['results']),2)
        with self.assertRaises(ValueError):w.consume(H('d'),b,m,c,lambda x:x)
    def test_drift_and_failure(self):
        m,c=H('a'),H('b')
        for data,fn in [(b'b',lambda x:x),(b'a',lambda x:1)]:
            w=Batch(m,c,[{'id':H('c'),'input_sha256':sha(b'a')}])
            with self.assertRaises(ValueError):w.consume(H('c'),data,m,c,fn)
            self.assertEqual(w.state,'FAILED')
            with self.assertRaises(ValueError):w.receipt()
            with self.assertRaises(ValueError):w.consume(H('c'),b'a',m,c,lambda x:x)
    def test_route(self):
        a={'text':'စာ','target_chars':2,'letter_marks':2,'nonempty_span_s':18,'duration_s':20,'nonempty_segments':2,'repeated_segments':0}
        b=a|{'target_chars':0,'text':'ab'}
        self.assertEqual(route(a,b)['conditional_choice'],'omni')
        self.assertEqual(route(b,a)['conditional_choice'],'whisper')
        self.assertEqual(route(a,a)['dual_choice'],'omni')
        empty=a|{'text':'','target_chars':0,'letter_marks':0,'nonempty_span_s':0,'nonempty_segments':0}
        self.assertEqual(route(empty)['route'],'VOCAL_REVIEW_AND_COMPARE')
        with self.assertRaises(ValueError):route(a,b|{'duration_s':21})
if __name__=='__main__':unittest.main()
