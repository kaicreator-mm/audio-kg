import ast, hashlib, json, unittest
from pathlib import Path
from build_associations import build, ROOT, resolve_pointer
from candidate_catalog import load_catalog, load_related

class RelatedTests(unittest.TestCase):
    def test_reproducible_manifest(self):
        self.assertEqual(build(),json.loads((ROOT/'ASSOCIATIONS.json').read_text()))
    def test_all_ids_have_related(self):
        rows=load_related(); self.assertEqual(set(rows),{x['id'] for x in load_catalog()['candidates']})
    def test_references_exact(self):
        for r in load_related().values():
            for k in ('source','test','experiment','evidence','experience','runtime_requirements'):
                self.assertEqual(hashlib.sha256((ROOT/r[k]['path']).read_bytes()).hexdigest(),r[k]['sha256'])
            for d in r['local_dependency_or_comparator_files']:
                self.assertEqual(hashlib.sha256((ROOT/d['path']).read_bytes()).hexdigest(),d['sha256'])
    def test_evidence_pointers_and_representative(self):
        for r in load_related().values():
            d=json.loads((ROOT/r['evidence']['path']).read_text())
            for s in r['evidence']['sections']:resolve_pointer(d,s)
            self.assertIn(r['test']['representative'],r['test']['direct_call_methods'])
    def test_not_execution_authority(self):
        for r in load_related().values():
            self.assertFalse(r['execution_authority']);self.assertEqual(r['quality'],'NOT_ASSESSED')
    def test_alternatives_only_same_unit(self):
        rows=load_related()
        for k,v in rows.items():
            self.assertNotIn(k,v['alternatives_same_unit'])
            self.assertEqual(set(v['alternatives_same_unit']),{i for i,r in rows.items() if i!=k and r['unit']==v['unit']})
    def test_unknown_route(self):
        with self.assertRaises(KeyError):load_related()['not-a-route']
    def test_test_command_not_dispatch(self):
        for r in load_related().values():
            self.assertEqual(r['test']['command'][:4],['python','-m','unittest','-v'])
            self.assertEqual(Path(r['test']['path']).parent.as_posix(),r['test']['cwd'])
