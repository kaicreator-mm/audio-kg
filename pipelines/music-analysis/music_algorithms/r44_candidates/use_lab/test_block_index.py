import unittest
import block_index as i
class BlockIndexTests(unittest.TestCase):
    def test_evidence(self):self.assertEqual(i.build(),i.read('BLOCK-EXPERIENCE.json'))
    def test_advisory_queries(self):
        for k in ('continuous-state','atomic-late-refusal','ir-spectrum-reuse'):
            r=i.query(k);self.assertIs(r['execution_authority'],False);self.assertEqual(r['quality'],'NOT_ASSESSED');self.assertTrue(r['measurements'])
