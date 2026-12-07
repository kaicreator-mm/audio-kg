import unittest
import v01_fixed_cohort as v
class Budget(unittest.TestCase):
    def test_longer_song_budget(self):
        n=12653568;cost=v.budgets(n)
        self.assertGreater(cost["prepare"]["output_bytes"],70*v.MIB)
        self.assertGreater(cost["mix_cpu"]["output_bytes"],40*v.MIB)
        self.assertGreaterEqual(cost["prepare"]["output_bytes"],n*8)
        self.assertGreaterEqual(cost["mix_cpu"]["output_bytes"],v.sap.mapped(n,44100,22050)*8)
    def test_scope(self):
        for frames,rate,channels in [(1,44100,2),(44100*361,44100,2),(882000,48000,2),(882000,44100,1)]:
            with self.assertRaisesRegex(ValueError,"clock scope"):v.budgets(frames,rate,channels)
    def test_bounded(self):
        for n in (882000,8006796,44100*360):
            b=v.budgets(n)
            self.assertTrue(all(x["gpu_bytes"]==x["provider_calls"]==0 and x["host_bytes"]==4*1024**3 for x in b.values()))
if __name__=="__main__":unittest.main()
