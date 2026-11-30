import unittest
from pcm_cache_contract import Cache,key
H=lambda x:x*64
R={'stream':0,'sample_rate':16000,'channels':1,'format':'s16le'}
class Test(unittest.TestCase):
    def test_identity_and_eviction(self):
        c=Cache(8)
        b,h=c.get(H('a'),H('b'),R,lambda:b'aaaa');self.assertFalse(h)
        self.assertEqual(c.get(H('a'),H('b'),R,lambda:self.fail()),(b,True))
        self.assertFalse(c.get(H('a'),H('b'),R|{'sample_rate':48000},lambda:b'bbbb')[1])
        self.assertFalse(c.get(H('a'),H('c'),R,lambda:b'cccc')[1]);self.assertEqual(c.size,8)
        self.assertFalse(c.get(H('a'),H('b'),R,lambda:b'aaaa')[1]);self.assertEqual(c.size,8)
    def test_bounds(self):
        c=Cache(8)
        for v in (b'',b'a',b'x'*10,bytearray(b'aaaa')):
            with self.assertRaises(ValueError):c.get(H('a'),H('b'),R,lambda:v)
        self.assertEqual(c.size,0)
    def test_channels_strict_integer(self):
        # #216 P2-01: bool, float and string channels must not pass the recipe check.
        for bad in (True,False,1.0,2.0,'1','2',None,[],complex(1,0)):
            with self.subTest(channels=repr(bad)),self.assertRaises(ValueError):key(H('a'),H('b'),R|{'channels':bad})
        for good in (1,2):self.assertEqual(len(key(H('a'),H('b'),R|{'channels':good})),64)
    def test_mono_stereo_distinct_identity(self):
        # Same source/decoder/stream/rate/format: mono and stereo are different cache entries.
        mono=key(H('a'),H('b'),R);stereo=key(H('a'),H('b'),R|{'channels':2})
        self.assertNotEqual(mono,stereo)
        c=Cache(16)
        self.assertFalse(c.get(H('a'),H('b'),R,lambda:b'aaaa')[1])
        self.assertFalse(c.get(H('a'),H('b'),R|{'channels':2},lambda:b'bbbb')[1]);self.assertEqual(c.size,8)
        self.assertTrue(c.get(H('a'),H('b'),R,lambda:self.fail())[1]);self.assertTrue(c.get(H('a'),H('b'),R|{'channels':2},lambda:self.fail())[1])
    def test_canonical_recipe_identity(self):
        # Identity depends on the exact recipe content, not key insertion order or the producer.
        self.assertEqual(key(H('a'),H('b'),{'format':'s16le','channels':1,'sample_rate':16000,'stream':0}),key(H('a'),H('b'),R))
        self.assertEqual(key(H('a'),H('b'),R),key(H('a'),H('b'),R))
        for changed in ({'stream':1},{'sample_rate':44100},{'format':'f32le'}):
            self.assertNotEqual(key(H('a'),H('b'),R),key(H('a'),H('b'),R|changed))
        self.assertNotEqual(key(H('a'),H('b'),R),key(H('c'),H('b'),R));self.assertNotEqual(key(H('a'),H('b'),R),key(H('a'),H('c'),R))
        for bad in (True,1.0,'0',None):
            with self.subTest(stream=repr(bad)),self.assertRaises(ValueError):key(H('a'),H('b'),R|{'stream':bad})
            with self.subTest(rate=repr(bad)),self.assertRaises(ValueError):key(H('a'),H('b'),R|{'sample_rate':bad})
if __name__=='__main__':unittest.main()
