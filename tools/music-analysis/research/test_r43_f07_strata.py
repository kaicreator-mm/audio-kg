import copy
import unittest
from r43_f07_strata import aggregate, STRATA, ARMS, STATES

CLIPS=tuple('clip'+str(i) for i in range(6))


def summary(lo=-10, hi=5, n=3):
    return dict(expected_frames=n,unknown_reference_frames=0,
        counts={a:{k:n if k=='MEASURED' else 0 for k in STATES} for a in ARMS},
        complete=True, harmonic_minus_arm_hz={a:((lo,hi),)*4 for a in ARMS[:-1]},
        reduction_10pct_margin_hz=(-4,-2),quality='NOT_ASSESSED',execution_authority=False)


class Strata(unittest.TestCase):
    def test_complete_equal_clip_no_pooling(self):
        records=tuple((c,s,'SCORED',summary(-10+i+s/100,5+i+s/100,i+1))
                      for s in STRATA for i,c in enumerate(CLIPS))
        r=aggregate(CLIPS,records)
        self.assertEqual(r['expected_pairs'],36)
        for s in STRATA:
            g=r['strata'][s]
            self.assertEqual(g['counts']['COMPLETE'],6)
            self.assertEqual(g['harmonic_minus_x41_hz'],(-7.5+s/100,7.5+s/100))
            self.assertEqual(g['reduction_margin_hz'],(-4,-2))
        self.assertFalse(r['execution_authority'])

    def test_missing_incomplete_failed(self):
        q=summary();q['counts']['HARMONIC']['MEASURED']-=1;q['counts']['HARMONIC']['ABSTAIN_POLES']+=1
        q.update(complete=False,harmonic_minus_arm_hz=None,reduction_10pct_margin_hz=None)
        g=aggregate(CLIPS,((CLIPS[0],50,'SCORED',q),(CLIPS[1],50,'FAIL',None)))['strata'][50]
        self.assertEqual(g['counts'],dict(COMPLETE=0,INCOMPLETE=1,FAIL=1,NOT_RUN=4))
        self.assertIsNone(g['harmonic_minus_x41_hz'])
        self.assertEqual(g['slots'][CLIPS[0]]['counts']['HARMONIC']['ABSTAIN_POLES'],1)

    def test_unresolved_margin_and_validation(self):
        q=summary();q['reduction_10pct_margin_hz']=None
        g=aggregate(CLIPS,tuple((c,50,'SCORED',q) for c in CLIPS))['strata'][50]
        self.assertEqual(g['harmonic_minus_x41_hz'],(-10,5));self.assertIsNone(g['reduction_margin_hz'])
        good=(CLIPS[0],50,'SCORED',summary())
        for bad in ((good,good),(('control',50,'SCORED',q),),((CLIPS[0],0,'SCORED',q),)):
            with self.assertRaises(ValueError): aggregate(CLIPS,bad)
        for k,v in [('complete',False),('expected_frames',0),('reduction_10pct_margin_hz',(0,float('nan'))),('execution_authority',True)]:
            b=copy.deepcopy(q);b[k]=v
            with self.assertRaises(ValueError): aggregate(CLIPS,((CLIPS[0],50,'SCORED',b),))


if __name__=='__main__': unittest.main()
