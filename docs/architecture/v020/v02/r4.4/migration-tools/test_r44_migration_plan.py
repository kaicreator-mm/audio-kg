import copy
import unittest
from r44_migration_plan import plan

def fixture():
    a={'tasks':[{'id':'A','native_issue':1,'depends_on':[]},{'id':'B','native_issue':2,'depends_on':['A']}]}
    b=copy.deepcopy(a);b['tasks'].append({'id':'P01','native_issue':None,'depends_on':['A']});b['tasks'][1]['depends_on']=['P01']
    s={'issues':[{'number':1,'state':'closed','blocked_by':[]},{'number':2,'state':'open','blocked_by':[1]}]}
    return a,b,s

class Tests(unittest.TestCase):
    def test_plan(self):
        a,b,s=fixture();p=plan(a,b,s,strict=False)
        self.assertEqual(p['create_tasks'],['P01']);self.assertEqual(p['remove_edges'],[('A','B')]);self.assertEqual(p['add_edges'],[('A','P01'),('P01','B')]);self.assertEqual(p['preserve_closed'],['A']);self.assertFalse(p['write_authority'])
    def reject(self, mutate):
        a,b,s=fixture();mutate(a,b,s)
        with self.assertRaises(ValueError):plan(a,b,s,strict=False)
    def test_cycle(self): self.reject(lambda a,b,s:b['tasks'][0]['depends_on'].append('B'))
    def test_missing_snapshot(self): self.reject(lambda a,b,s:s['issues'].pop())
    def test_mapping_drift(self): self.reject(lambda a,b,s:b['tasks'][0].update(native_issue=3))
    def test_edge_drift(self): self.reject(lambda a,b,s:s['issues'][1].update(blocked_by=[]))
    def test_duplicate(self): self.reject(lambda a,b,s:b['tasks'].append(copy.deepcopy(b['tasks'][0])))
    def test_unexpected_new_mapping(self): self.reject(lambda a,b,s:b['tasks'][2].update(native_issue=4))
    def test_unmapped_dependency(self): self.reject(lambda a,b,s:s['issues'][1].update(blocked_by=[1,999]))
    def test_strict_counts(self):
        with self.assertRaises(ValueError):plan(*fixture())
if __name__=='__main__': unittest.main()
