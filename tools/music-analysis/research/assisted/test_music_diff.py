import unittest
from music_diff import compare
def row(a,b,l):return dict(start_ms=a,end_ms=b,state='TRIAD' if l else 'AMBIGUOUS',label=l)
def cand(p,rs):return dict(provider=p,value={'intervals':rs})
class T(unittest.TestCase):
    def test_same_labels_different_bounds(self):
        x=compare([cand('A',[row(0,20000,'C:maj')]),cand('B',[row(0,10000,'C:maj'),row(10000,20000,'C:maj')])])
        self.assertEqual(x['ms'],{'SAME_TRIAD':20000})
    def test_abstain_not_agree(self):
        x=compare([cand('A',[row(0,10000,None),row(10000,20000,'C:maj')]),cand('B',[row(0,15000,None),row(15000,20000,'D:min')])])
        self.assertEqual(x['ms'],{'ALL_ABSTAIN':10000,'DISAGREE':10000})
    def test_grid(self):
        x=compare([cand('A',[row(0,10000,'C:maj'),row(10000,20000,'G:maj')]),cand('B',[row(0,15000,'C:maj'),row(15000,20000,'G:maj')])])
        self.assertEqual(x['ms'],{'SAME_TRIAD':15000,'DISAGREE':5000})
if __name__=='__main__':unittest.main()
