import unittest
import v02_r1_retained as r
class TestRetained(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(r.task(5,0),5)
        self.assertEqual(r.task(10,0),9)
        self.assertEqual(r.task(6,2),5)
        for n,k in ((1,0),(13,0),(5,1),(61,0),(6,3)):
            with self.assertRaises(ValueError):r.task(n,k)
    def test_bounds(self):
        c=dict(sample_rate_hz=44100,frame_count=44100*100,source_channels=2)
        self.assertEqual(r.bound(c,0),[0,882000])
        self.assertEqual(r.bound(c,1),[1764000,2646000])
        self.assertEqual(r.bound(c,2),[3528000,4410000])
        with self.assertRaises(ValueError):r.bound(c,3)
if __name__=="__main__":unittest.main()
