import unittest
from candidate_catalog import load_catalog


class CandidateCatalogTests(unittest.TestCase):
    def test_exact_candidate_identities_and_scope(self):
        obj = load_catalog()
        self.assertEqual(len(obj['candidates']), 148)
        self.assertEqual(len({x['id'] for x in obj['candidates']}), 148)
        self.assertFalse(obj['execution_authority'])
        self.assertTrue(all(x['quality'] == 'NOT_ASSESSED' for x in obj['candidates']))

    def test_all_have_replay_evidence_and_constraints(self):
        from candidate_catalog import ROOT
        for x in load_catalog()['candidates']:
            self.assertTrue((ROOT / x['evidence']).is_file())
            self.assertTrue(x['limitations'] and x['parameter_bounds'] and x['output_geometry'])
            self.assertFalse(x['execution_authority'])


if __name__ == '__main__':
    unittest.main()
