import unittest
from v02_policy_reference_bridge import build,evaluate,ROUTES
A=[0,'maj']; B=[1,'min']
def row(a,b,label):return dict(start_frame=a,end_frame=b,label=label)
def item(n,section=0,rate=1,gap=True,fill=A):
    lo=section*20*rate; hi=lo+20*rate
    raw=[row(lo,hi,None if gap else A)]
    harm=[row(lo,hi,fill)]
    return dict(key=[n,section],source=str(n),rate=rate,lo=lo,hi=hi,routes=dict(raw_cqt=raw,raw_stft=raw,adaptive_cqt=raw,hpss_cqt=harm,hpss_stft=harm))
def ref(x,label=A):return dict(**{k:x[k] for k in ('key','source','rate','lo','hi')},group=x['source'],reference=[row(x['lo'],x['hi'],label)])
class Tests(unittest.TestCase):
    def test_reference_does_not_change_budget(self):
        a,b=item(41),item(42)
        x=evaluate([a,b],[ref(b)])
        self.assertEqual(x['budgets']['first']['half']['selected'],[(41,0)])
        self.assertEqual(x['first']['routes']['gap_half']['accuracy_on_all_reference'],0)
        self.assertEqual(x['first']['routes']['gap_all']['accuracy_on_all_reference'],1)
    def test_wrong_fill_not_accuracy(self):
        a=item(41,fill=B)
        x=evaluate([a],[ref(a)])['combined']['routes']
        self.assertEqual(x['gap_all']['coverage'],1)
        self.assertEqual(x['gap_all']['accuracy_on_all_reference'],0)
        self.assertEqual(x['gap_all']['wrong_seconds'],20)
    def test_preserve_and_conflict(self):
        a=item(41,gap=False,fill=B)
        x=evaluate([a],[ref(a)])['combined']['routes']
        self.assertEqual(x['full_fusion']['abstained_seconds'],20)
        self.assertEqual(x['gap_all']['correct_seconds'],20)
    def test_all_routes_and_split(self):
        a,b=item(41,rate=22050),item(41,1,rate=22050)
        x=evaluate([a,b],[ref(a),ref(b)])
        self.assertEqual(set(x['combined']['routes']),set(ROUTES))
        self.assertEqual(x['combined']['routes']['gap_all']['correct_seconds'],40)
        self.assertEqual(x['first']['intervals'],1); self.assertEqual(x['representative']['intervals'],1)
    def test_reject_mismatch(self):
        a=item(41); r=ref(a); r['source']='wrong'
        with self.assertRaises(ValueError):evaluate([a],[r])
        with self.assertRaises(ValueError):evaluate([a],[ref(a),ref(a)])
        with self.assertRaises(ValueError):evaluate([a],[ref(item(42))])
    def test_reject_missing_and_duplicate(self):
        a=item(41)
        with self.assertRaises(ValueError):build([a,a])
        del a['routes']['adaptive_cqt']
        with self.assertRaises(ValueError):build([a])
if __name__=='__main__':unittest.main()
