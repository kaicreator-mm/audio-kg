import unittest
import p09_native_batch_control as p
def clock(ch=2,rate=44100,seconds=60):return dict(sample_rate_hz=rate,frame_count=rate*seconds,source_channels=ch)
def scope(c):return dict(format="audio-kg-r82-dev-canary-scope/1",clock=c,ordinal=2,acceptedClaims=0)
class TestR82Geometry(unittest.TestCase):
    def test_historical_default_unchanged(self):
        p.batch_clock_gate(clock())
        with self.assertRaises(ValueError):p.batch_clock_gate(clock(1))
        with self.assertRaises(ValueError):p.batch_clock_gate(clock(rate=48000))
    def test_explicit_mono_canary(self):
        c=clock(1);p.batch_clock_gate(c,geometry_profile="R82_DEV_CANARY",authority=scope(c))
        c=clock(2);p.batch_clock_gate(c,geometry_profile="R82_DEV_CANARY",authority=scope(c))
    def test_canary_refuses_drift(self):
        for c in (clock(rate=48000),clock(seconds=361),clock(seconds=19)):
            with self.assertRaises(ValueError):p.batch_clock_gate(c,geometry_profile="R82_DEV_CANARY",authority=scope(c))
        c=clock(1)
        for a in (None,scope(clock()),dict(scope(c),ordinal=5),dict(scope(c),acceptedClaims=1)):
            with self.assertRaises(ValueError):p.batch_clock_gate(c,geometry_profile="R82_DEV_CANARY",authority=a)
        with self.assertRaises(ValueError):p.batch_clock_gate(c,geometry_profile="arbitrary",authority=scope(c))
if __name__=="__main__":unittest.main()
