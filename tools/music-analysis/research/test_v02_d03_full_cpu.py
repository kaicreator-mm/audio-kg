import unittest
from v02_d03_full_cpu import intervals
class FullNative(unittest.TestCase):
    def test_full_tail(self):
        rate=44100;n=10531584
        rows,whole=intervals(n,rate)
        self.assertEqual(len(rows),30)
        self.assertEqual(rows[0][0],0)
        self.assertEqual(rows[-1][1],238*rate)
        self.assertEqual(n-whole,35784)
        self.assertTrue(all(a<b and (b-a)%rate==0 and b-a<=8*rate for a,b in rows))
        self.assertTrue(all(a[1]==b[0] for a,b in zip(rows,rows[1:])))
    def test_exact_block_and_partial(self):
        self.assertEqual(intervals(16*48000,48000), ([(0,384000),(384000,768000)],768000))
        self.assertEqual(intervals(8000*9+17,8000), ([(0,64000),(64000,72000)],72000))
