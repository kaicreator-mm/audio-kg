"""Preflight validation only; no actual migration compiler or runtime execution."""
import json,pathlib,shutil,tempfile,unittest
import inventory as inv
import validate_prep as v
HERE=pathlib.Path(__file__).resolve().parent
class Prep(unittest.TestCase):
    def fixture(self,file,old,new,error):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)
            for name in ('inventory.json','w8-priority-draft.tsv','w8-priority-authority.tsv','w8-priority-notes.tsv','w8-priority-concepts.tsv'):
                shutil.copyfile(HERE/name,p/name)
            q=p/file;s=q.read_text();self.assertIn(old,s);q.write_text(s.replace(old,new,1))
            with self.assertRaisesRegex(ValueError,error):v.validate(p)
    def test_frozen_partition_and_draft(self):
        d=inv.build()
        self.assertEqual(d,json.loads((HERE/'inventory.json').read_text()))
        self.assertEqual(len(d['claims']),372)
        self.assertEqual(sum(len(x['case_view_refs']) for x in d['claims']),1488)
        self.assertEqual(sum(x['exact_pilot_reuse_candidate'] for x in d['claims']),10)
        self.assertEqual(len(d['priority_inbound_prior_edges']),15)
        self.assertEqual(v.validate(),json.loads((HERE/'draft-summary.json').read_text()))
    def test_tampered_inventory(self):
        self.fixture('inventory.json','"remaining_new_candidates": 362','"remaining_new_candidates": 361','frozen inventory mismatch')
    def test_missing_clock_premise(self):
        self.fixture('w8-priority-draft.tsv',',P.no_unaccounted_frame_loss','', 'draft selected obligation')
    def test_wrong_permission(self):
        self.fixture('w8-priority-draft.tsv','A.scoped_project_revision_permission','A.project_dependency_distribution_permission','authority scope mismatch')
    def test_source_conflation(self):
        self.fixture('w8-priority-draft.tsv','actual_clock=VERIFY:','actual_clock=SOURCE:','source evidence leak')
    def test_unregistered_concept(self):
        self.fixture('w8-priority-draft.tsv','audio_format,timebase,acoustics','unregistered_draft_concept,timebase,acoustics','target or concepts')
    def test_colliding_target(self):
        self.fixture('w8-priority-draft.tsv','w8_resampling_vs_rate_reinterpretation','w8_interleaved_frame_clock_distinction','target or concepts')
    def test_unknown_note_target(self):
        self.fixture('w8-priority-notes.tsv','|actual_clock|','|not_a_variant|','scope note coverage')
if __name__=='__main__':unittest.main()
