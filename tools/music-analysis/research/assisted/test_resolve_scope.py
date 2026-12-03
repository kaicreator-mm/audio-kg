import unittest,copy
from resolve_scope import resolve
class Scope(unittest.TestCase):
    def setUp(self):
        self.rows=[]
        for i in range(11):
            p='development-a0' if i<2 else 'development-six' if i<8 else 'prospective-evaluation-three'
            for j in range(4):self.rows.append(dict(unit=f'{i*4+j:064x}',content_sha=f'{i:064x}',partition=p,start_ms=j*20000,end_ms=(j+1)*20000))
        self.manifest=dict(status='READY_FOR_QUALIFIED_BLIND_LISTENING_NOT_ANNOTATED',units=[dict(unit=r['unit'],duration_ms=20000,reference_status='UNANNOTATED') for r in reversed(self.rows)])
    def test_split(self):
        s=resolve(list(reversed(self.rows)),self.manifest,'pin')
        self.assertEqual(set(s['units']),{r['unit'] for r in self.rows[:32]})
    def test_mixed_track(self):
        self.rows[0]['partition']='prospective-evaluation-three'
        with self.assertRaises(ValueError):resolve(self.rows,self.manifest,'pin')
    def test_invalid_manifest(self):
        self.manifest['units'][0]['reference_status']='TEXT'
        with self.assertRaises(ValueError):resolve(self.rows,self.manifest,'pin')
    def test_duplicate(self):
        self.rows[-1]=copy.deepcopy(self.rows[0])
        with self.assertRaises(ValueError):resolve(self.rows,self.manifest,'pin')
if __name__=='__main__':unittest.main()
