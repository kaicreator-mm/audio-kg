"""W1 author regressions; original frozen packs used as source, not synthetic truth."""
import copy,json,pathlib,tempfile,unittest
import catalog as c
class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat=c.build();root=c.ROOT;idx=json.loads((root/'queries/integration/controller-input.json').read_text())
        cls.packs=[json.loads((root/e['pack']).read_text()) for e in idx['entries']]
        cls.records={c.ref(r):r for p in cls.packs for r in p['records']}
        cls.edges=[e for p in cls.packs for e in p['edges']];cls.bindings=[b for p in cls.packs for b in p['bindings']]
        cls.owned={c.ref(r) for p in cls.packs if p['owner'] in c.OWNERS for r in p['records']}
        cls.pilot=json.loads((root/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())
    def test_scope_and_determinism(self):
        s=c.summary(self.cat)
        self.assertEqual((s['mapped_claims'],s['new_mappings'],s['reused_pilot'],s['case_views'],s['case_bindings']),(62,55,7,248,324))
        self.assertEqual(c.canonical(self.cat),c.canonical(c.build()))
        self.assertEqual(s['source_claim_count'],1024)
        self.assertEqual(sum(v=='UNMIGRATED_REQUIRED' for v in s['external_required_mappings'].values()),5)
    def test_exact_raw_records_edges_bindings(self):
        self.assertTrue(self.owned<=set(self.cat['records']))
        self.assertTrue(all(self.records[i]==r for i,r in self.cat['records'].items()))
        selected=set(self.cat['claims'])
        self.assertEqual(self.cat['edges'],[e for e in self.edges if e['from'] in self.owned or e['to'] in self.owned])
        self.assertEqual(self.cat['bindings'],[b for b in self.bindings if b['view'] in self.owned or b['claim'] in selected])
        for i,row in self.cat['claims'].items():
            self.assertEqual(row['outgoing_edge_ids'],[e['id'] for e in self.edges if e['from']==i])
            self.assertEqual(row['requires'],sorted(e['to'] for e in self.edges if e['from']==i and e['type']=='requires'))
            self.assertEqual(set(row['case_binding_ids']),{b['id'] for b in self.bindings if b['view'] in row['case_view_refs']})
            self.assertEqual(len(row['case_view_refs']),4)
            for v in row['case_view_refs']:self.assertEqual(self.cat['records'][v]['evidenceKind'],'SYNTHETIC_EXPECTED_NOT_OBSERVED')
            for src in row['source_refs']:self.assertEqual(self.cat['records'][src]['rights'],'UNKNOWN_NO_IMPORT')
        self.assertEqual(self.cat['required_edges'],[e for e in self.edges if e['from'] in self.cat['required_closure'] and e['type']=='requires'])
        self.assertEqual(self.cat['closure_support_edges'],[e for e in self.edges if e['from'] in self.cat['required_closure'] and e['type']=='supported_by'])
        for e in self.cat['closure_support_edges']:
            self.assertIn(e['to'],self.cat['records'])
            self.assertTrue(set(self.records[e['to']]['sources'])<=set(self.cat['records']))
    def test_exact_pilot_reuse(self):
        for i,row in self.cat['claims'].items():
            m=row['mapping']
            if i in self.pilot['claims']:
                p=self.pilot['claims'][i];self.assertEqual(m['semantic'],p['semantic']);self.assertEqual(m['annotation'],p['annotation']);self.assertEqual(m['scope'],p['scope'])
            else:self.assertEqual(m['mapping_origin'],'W1_PROPOSED')
    def test_every_mapping_condition_and_authority(self):
        targets=set()
        for i,row in self.cat['claims'].items():
            d=c.describe(self.cat,i)
            self.assertFalse(d['dispatch_authorized']);self.assertFalse(d['rights_authorized']);self.assertEqual(d['acceptedClaims'],0)
            self.assertTrue(d['candidate_inputs'] and d['conditions']);self.assertTrue(all(x['state']=='UNMEASURED_OR_UNAVAILABLE' for x in d['candidate_inputs']))
            self.assertEqual(d['claim'],self.records[i])
            if row['mapping']['mapping_origin']=='W1_PROPOSED':
                self.assertNotIn(d['goal'],targets);targets.add(d['goal'])
                self.assertIn('SOURCE_PROVENANCE',{x['category'] for x in d['conditions']})
                self.assertTrue({'DOMAIN_SCOPE','REPRESENTATION_OR_NUMERIC_PREMISE'}&{x['category'] for x in d['conditions']})
                self.assertTrue({'SOURCE','VERIFY','PREMISE','INTENT','AUTHORITY'}>={v['kind'] for v in row['mapping']['target_variants'].values()})
                self.assertTrue(all(x['state']=='UNKNOWN' and x['implementation']=='EXTERNAL_OR_UNIMPLEMENTED' for x in d['conditions']))
                self.assertTrue(all(x['phase']=='RESTRICTED_USE_ONLY' for x in d['conditions'] if x['category']=='AUTHORITY'))
                self.assertEqual(row['mapping']['candidate_proxies'],[])
                m=row['mapping'];raw=self.records[i];ctx=self.records[row['context_ref']]
                self.assertEqual(m['original_kind'],raw['kind'])
                for k,value in [('statement',raw['statement']),('condition',ctx['condition']),('limits',raw['limits'])]:
                    self.assertEqual(c.restore(m['source_views'][k]),value)
                self.assertTrue(all(x['phase']=='TASK_CHANGE_ONLY' for x in d['conditions'] if x['category']=='TASK_INTENT'))
                self.assertEqual(m['evidence_admission'],'NONE')
        self.assertEqual(len(targets),55)
    def test_scope_and_dependencies(self):
        q=c.query(self.cat,['lexical_tone'],'zh','MYANMAR_SPEECH')
        self.assertEqual(q['root_states']['K13-CL-LA02@1'],'NOT_APPLICABLE')
        self.assertNotIn('K13-CL-LA12@1',q['review_roots'])
        q=c.query(self.cat,['lexical_tone'],'my')
        self.assertEqual(q['root_states']['K13-CL-LA02@1'],'SCOPE_CONTEXT_REQUIRED')
        self.assertEqual(q['root_states']['K13-CL-LA03@1'],'SCOPE_CONTEXT_REQUIRED')
        q=c.query(self.cat,['lexical_tone'],'my',['MYANMAR_HISTORICAL','MYANMAR_SPEECH'])
        self.assertIn('K13-CL-LA03@1',q['review_roots']);self.assertFalse(q['context_verified'])
        self.assertEqual(q['root_states']['K13-CL-LA03@1'],'INSUFFICIENT_EVIDENCE')
        q=c.query(self.cat,['translation'],'en')
        self.assertEqual(q['root_states']['K13-CL-LA04@1'],'BLOCKED_DEPENDENCY_MAPPING')
        self.assertEqual(q['root_states']['K13-CL-LA14@1'],'BLOCKED_DEPENDENCY_MAPPING')
        self.assertIn('K15-CL-GV02@1',q['dependency_states'])
        self.assertNotIn('K13-CL-LA04@1',q['review_roots'])
        q=c.query(self.cat,['history'],'ja')
        self.assertIn('K16-CL-MU01@1',q['review_roots'])
        self.assertNotIn('K16-CL-MU04@1',q['review_roots'])
    def test_all_concepts_all_languages(self):
        concepts=sorted({v for row in self.cat['claims'].values() for v in c.concepts(row['mapping'])})
        n=0
        for lang in c.LANGS:
            for context in sorted(c.CONTEXTS):
                for concept in concepts:
                    q=c.query(self.cat,[concept],lang,context);n+=1
                    self.assertTrue(q['matched_roots'])
                    self.assertFalse(q['dispatch_authorized']);self.assertFalse(q['rights_authorized']);self.assertFalse(q['context_verified'])
                    self.assertEqual(q['acceptedClaims'],0)
                    self.assertTrue(all(q['root_states'][i]=='INSUFFICIENT_EVIDENCE' for i in q['review_roots']))
        self.assertGreater(n,1000)
    def test_unknown_query_and_malformed_dependency(self):
        for args in ((['not_a_concept'],'my'),([], 'my'),(['lyrics'],'xx'),(['lyrics'],'my',['UNSPECIFIED','MYANMAR_SPEECH'])):
            with self.assertRaises(ValueError):c.query(self.cat,*args)
        bad=copy.deepcopy(self.cat);bad['required_closure']['K13-CL-LA02@1']['requires']=['K13-CL-LA03@1']
        with self.assertRaisesRegex(ValueError,'cycle'):c.query(bad,['lexical_tone'],'my')
        bad=copy.deepcopy(self.cat);bad['required_closure']['K13-CL-LA02@1']['requires']=['nonexistent']
        with self.assertRaisesRegex(ValueError,'unresolved'):c.query(bad,['lexical_tone'],'my')
    def test_missing_duplicate_and_invalid_mappings(self):
        src=(c.HERE/'w1-mappings.tsv').read_text();lines=src.splitlines()
        for changed in ('\n'.join(lines[:-1]),src+'\n'+lines[1],src.replace('|MYANMAR_SCRIPT|','|UNRECOGNIZED|',1)):
            with tempfile.TemporaryDirectory() as tmp:
                p=pathlib.Path(tmp)/'m.tsv';p.write_text(changed)
                with self.assertRaises(ValueError):c.build(mappings_path=p)
    def test_pack_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);original=c.ROOT
            idx=json.loads((original/'queries/integration/controller-input.json').read_text())
            paths=list(c.PINS)+[e[k] for e in idx['entries'] for k in ('manifest','pack')]
            bad=idx['entries'][0]['pack']
            for rel in paths:
                dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True)
                if rel==bad:dest.write_bytes((original/rel).read_bytes()+b' ')
                else:dest.symlink_to(original/rel)
            with self.assertRaisesRegex(ValueError,'pack drift'):c.build(root,c.HERE/'w1-mappings.tsv')
    def test_exact_input_pin_rejects_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);p=root/'queries/integration/controller-input.json';p.parent.mkdir(parents=True)
            p.write_bytes((c.ROOT/'queries/integration/controller-input.json').read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'frozen input drift'):c.build(root)
if __name__=='__main__':unittest.main()
