import unittest
from s03_interval_assets import interval_capacity
class Tests(unittest.TestCase):
    def test_exact_exception(self):
        s="b38f82cd0f4b6ff4628ae6fe8ae58360b4d03b95fb48cb192723d58c6f3b7fed";p="72e2c123eabe3e9226732270d21a52a961ca5b8b65b33bb61ceb2807da60f478";r={"eff47a8b176bd6a430ed5861b21276983a3994f7389626bed1a692cdb6b7f0b4"}
        self.assertEqual(interval_capacity(True,s,p,r),1024)
        self.assertEqual(interval_capacity(False,s,p,r),256)
        for a,b,c in (("0"*64,p,r),(s,"0"*64,r),(s,p,{"0"*64}),(s,p,r|{"0"*64})):
            self.assertEqual(interval_capacity(True,a,b,c),512)
