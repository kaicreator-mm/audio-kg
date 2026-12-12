import unittest
from r43_formant_pair import ARMS, score, _difference_bounds

T=(960,1920)
R=((490,510),(1490,1510),(2490,2510),(3490,3510))

def setup():
    truth={t:R for t in T}
    offsets={'BYPASS':100,'EXACT_X41':40,'FULL_BIN':60,'HARMONIC':20}
    arms={a:{t:dict(state='MEASURED',hz=tuple(x+offsets[a] for x in (500,1500,2500,3500))) for t in T} for a in ARMS}
    return truth,arms

class PairTests(unittest.TestCase):
    def test_paired_bounds(self):
        r,a=setup(); q=score(3840,T,r,a)
        self.assertTrue(q['complete']);self.assertEqual(q['arm_error_hz']['HARMONIC'],((10,30),)*4)
        self.assertEqual(q['harmonic_minus_arm_hz']['BYPASS'],((-80,-80),)*4)
        self.assertEqual(q['harmonic_minus_arm_hz']['EXACT_X41'],((-20,-20),)*4)
        self.assertAlmostEqual(q['reduction_lower_pct'],200/3)
        self.assertLess(q['reduction_10pct_margin_hz'][1],0)
        self.assertFalse(q['execution_authority']);self.assertEqual(q['quality'],'NOT_ASSESSED')
        print('PAIRED',q['reduction_lower_pct'],q['reduction_upper_pct'],q['reduction_10pct_margin_hz'])
    def test_shared_breakpoints(self):
        self.assertEqual(_difference_bounds(500,520,490,530),(-20,20))
        self.assertEqual(_difference_bounds(500,520,500,520,.9),(-18,20))
    def test_denominator_and_zero(self):
        r,a=setup();a['HARMONIC'][T[0]]=dict(state='ABSTAIN_POLES',hz=None);r[T[1]]=None
        q=score(3840,T,r,a);self.assertFalse(q['complete']);self.assertEqual(q['unknown_reference_frames'],1)
        self.assertEqual(q['counts']['HARMONIC']['ABSTAIN_POLES'],1);self.assertIsNone(q['reduction_lower_pct'])
        r,a=setup();a['BYPASS']={t:dict(state='MEASURED',hz=(500,1500,2500,3500)) for t in T}
        q=score(3840,T,r,a);self.assertTrue(q['complete']);self.assertIsNone(q['reduction_10pct_margin_hz']);self.assertIsNone(q['reduction_upper_pct'])
    def test_negative_and_invalid(self):
        r,a=setup();a['HARMONIC']=a['BYPASS'].copy();q=score(3840,T,r,a)
        self.assertGreater(q['reduction_10pct_margin_hz'][0],0)
        r,a=setup();del a['FULL_BIN'][T[0]]
        with self.assertRaises(ValueError):score(3840,T,r,a)
        r,a=setup();r[T[0]]=((490,1600),*R[1:])
        with self.assertRaises(ValueError):score(3840,T,r,a)
        r,a=setup();a['HARMONIC'][T[0]]=dict(state='FAILED_FIT',hz=(500,1500,2500,3500))
        with self.assertRaises(ValueError):score(3840,T,r,a)

if __name__=='__main__':unittest.main()
