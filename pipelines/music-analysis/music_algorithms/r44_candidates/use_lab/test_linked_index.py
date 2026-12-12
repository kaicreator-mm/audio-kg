import unittest
import linked_index as m
class LinkedIndexTests(unittest.TestCase):
    def test_exact(self):self.assertEqual(m.build(),m.read('LINKED-EXPERIENCE.json'))
    def test_queries(self):
        for k in ('linked-stereo','optional-jit','stereo-rollback'):
            q=m.query(k);self.assertFalse(q['execution_authority']);self.assertEqual(q['quality'],'NOT_ASSESSED');self.assertTrue(q['measurements'])
