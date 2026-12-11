import unittest
from r43_key_comparator import compare


class KeyComparator(unittest.TestCase):
    def test_disagreement(self):
        # Complete C-major pitch-class set, observed between D# and E.
        r=compare((60,62,64,65,67,69,71,63.45))
        self.assertEqual(len(r['compatible_pitch_class_sets']),1)
        self.assertEqual(r['rows'][-1]['nearest']['target_midi'],63)
        self.assertEqual(r['rows'][-1]['key']['target_midi'],64)
        self.assertTrue(all(q['key']['state']=='NO_CHANGE' for q in r['rows'][:-1]))
        print('DISTINCT',r['rows'][-1],flush=True)
    def test_ambiguous_key(self):
        r=compare((60,64,67,65.5))
        self.assertGreater(len(r['compatible_pitch_class_sets']),1)
        self.assertEqual(r['rows'][-1]['key']['state'],'ABSTAIN_AMBIGUOUS')
        self.assertEqual(r['rows'][-1]['nearest']['state'],'ABSTAIN_AMBIGUOUS')
        r=compare((60,62,61.4))
        self.assertEqual(r['rows'][-1]['key']['state'],'ABSTAIN_KEY_UNSUPPORTED')
    def test_stable_and_band(self):
        r=compare((60,62,64,65,67,69,71,None,60.1,60.2,60.38,60.62))
        self.assertEqual(r['rows'][7]['key']['state'],'ABSTAIN_UNVOICED')
        self.assertEqual(r['rows'][8]['nearest']['state'],'NO_CHANGE')
        self.assertEqual(r['rows'][9]['key']['state'],'ABSTAIN_AMBIGUOUS')
        self.assertEqual(r['rows'][10]['key']['target_midi'],60)
        self.assertEqual(r['rows'][11]['nearest']['target_midi'],61)
        self.assertEqual(r['rows'][11]['key']['target_midi'],60)
    def test_inconsistent_and_invalid(self):
        r=compare((60,61,62,63,64,65,66,67,68,69,70,71,60.45))
        self.assertEqual(r['compatible_pitch_class_sets'],())
        self.assertEqual(r['rows'][-1]['key']['state'],'ABSTAIN_KEY_UNSUPPORTED')
        for x in ((),[60],(True,),(float('nan'),),(100,),(None,)*257):
            with self.assertRaises(ValueError):compare(x)

if __name__=='__main__':unittest.main(verbosity=2)
