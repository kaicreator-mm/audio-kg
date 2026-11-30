import unittest
from pcm_cache_contract import Cache
H=lambda x:x*64
class Test(unittest.TestCase):
    def test_identity_and_eviction(self):
        r={'stream':0,'sample_rate':16000,'channels':1,'format':'s16le'};c=Cache(8)
        b,h=c.get(H('a'),H('b'),r,lambda:b'aaaa');self.assertFalse(h)
        self.assertEqual(c.get(H('a'),H('b'),r,lambda:self.fail()),(b,True))
        self.assertFalse(c.get(H('a'),H('b'),r|{'sample_rate':48000},lambda:b'bbbb')[1])
        self.assertFalse(c.get(H('a'),H('c'),r,lambda:b'cccc')[1]);self.assertEqual(c.size,8)
        self.assertFalse(c.get(H('a'),H('b'),r,lambda:b'aaaa')[1]);self.assertEqual(c.size,8)
    def test_bounds(self):
        r={'stream':0,'sample_rate':16000,'channels':1,'format':'s16le'};c=Cache(8)
        for v in (b'',b'a',b'x'*10,bytearray(b'aaaa')):
            with self.assertRaises(ValueError):c.get(H('a'),H('b'),r,lambda:v)
        self.assertEqual(c.size,0)
if __name__=='__main__':unittest.main()
