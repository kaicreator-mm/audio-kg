import unittest
import file_index as m
class FileIndexTests(unittest.TestCase):
    def test_exact(self):self.assertEqual(m.build(),m.read('FILE-EXPERIENCE.json'))
    def test_queries(self):
        for k in ('file-state','staged-publication','file-memory'):
            r=m.query(k);self.assertFalse(r['execution_authority']);self.assertEqual(r['quality'],'NOT_ASSESSED');self.assertTrue(r['measurements'])
