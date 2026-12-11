import unittest
import numpy as np
from scipy.signal import lfilter
from r43_formant_measure import measure,score

BANDS=((300,1000),(1100,2300),(2400,3500))
TICKS=tuple(range(12000,48000-12000,960))

class Formant(unittest.TestCase):
    def test_recording_free_known_poles(self):
        f=(650,1550,2850)
        poles=[np.exp((-np.pi*100+2j*np.pi*h)/48000) for h in f]
        den=np.poly(poles+[p.conjugate() for p in poles]).real
        x=lfilter([1.],den,np.random.default_rng(41907).normal(size=48000))
        x=(x/np.max(abs(x))*.8).astype('<f4')
        m=measure(x,TICKS,BANDS)
        s=score(len(x),TICKS,BANDS,dict.fromkeys(TICKS,f),m['rows'])
        print('CONTROL',s,flush=True)
        self.assertGreater(s['measured'],0)
        self.assertLess(s['observed_mae_cents'],150)
        self.assertEqual(s['known'],len(TICKS))
        self.assertEqual(s['measured']+s['abstained']+s['failed'],len(TICKS))
    def test_silence_and_missing(self):
        ticks=(12000,12960)
        m=measure(np.zeros(48000,dtype='<f4'),ticks,BANDS)
        self.assertTrue(all(r['state']=='ABSTAIN_SILENCE' for r in m['rows'].values()))
        truth=dict.fromkeys(ticks,(650,1550,2850))
        m['rows'][ticks[0]]={'state':'MEASURED','hz':truth[ticks[0]]}
        s=score(48000,ticks,BANDS,truth,m['rows'])
        self.assertEqual(s['observed_mae_cents'],0)
        self.assertIsNone(s['complete_mae_cents'])
        del m['rows'][ticks[0]]
        with self.assertRaises(ValueError):score(48000,ticks,BANDS,truth,m['rows'])
    def test_clock_and_invalid(self):
        x=np.zeros(48000,dtype='<f4')
        for ticks in ((12001,), (12000,12003),(0,)):
            with self.assertRaises(ValueError):measure(x,ticks,BANDS)
        with self.assertRaises(ValueError):measure(x,(12000,),((300,1000),(900,2000)))
        s=score(48000,(12000,),BANDS,{12000:None},{12000:{'state':'FAILED_FIT','hz':None}})
        self.assertEqual(s['unassessed'],1)
        self.assertEqual(s['outcome_counts']['FAILED_FIT'],1)
        self.assertIsNone(s['complete_mae_cents'])

if __name__=='__main__':unittest.main()
