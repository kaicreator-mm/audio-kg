import copy,json,pathlib,tempfile,unittest,types,sys
import test_knowledge_runtime as fixtures
from knowledge_consumption import runtime as kr,semantic as sem,replay
from knowledge_consumption.conditions import available,claim_conditions,for_rule
from knowledge_consumption.compile_overlay import MY
import unified,language_profile as lp
from unittest.mock import patch
P=pathlib.Path;HERE=P(__file__).resolve().parent
class Semantic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.k=kr.load()
    def test_full_contract_and_reversible_text(self):
        self.assertEqual(set(sem.CONTRACTS),set(self.k['claims']))
        for i,c in self.k['claims'].items():
            s=c['semantic'];self.assertTrue(s['concepts'] and s['candidate_inputs'] and s['reference_conditions'])
            for key,original in [('statement',c['claim']['statement']),('condition',c['context']['condition']),('limits',c['claim']['limits'])]:
                self.assertEqual(sem.restore(s['source_views'][key]),original)
            self.assertEqual([x['edge'] for x in s['dependency_dispositions']],c['required_edges'])
            self.assertTrue(all(x['effective']=='REQUIRED_UNCHANGED' for x in s['dependency_dispositions']))
        self.assertEqual(sum(bool(c['semantic']['split_proposal']) for c in self.k['claims'].values()),32)
        self.assertTrue(all(c['semantic']['split_proposal'] for c in self.k['claims'].values() if c['annotation']['granularity']=='MIXED_REVIEW'))
    def test_concept_discovery_not_stage_roots(self):
        for l in ('my','zh','en','ja'):
            r=sem.query(self.k,['音分'],l)
            self.assertIn('K01-CL-02-04-01@1',r['matched_roots'])
            self.assertIn('K01-CL-02-04-02@1',r['matched_roots'])
            self.assertEqual(r['acceptedClaims'],0);self.assertFalse(r['dispatch_authorized'])
            r=sem.query(self.k,['声调','旋律'],l)
            if l!='my':self.assertFalse(MY&set(r['review_refs']))
            self.assertEqual(r['concepts'],['lexical_tone','melody'])
        self.assertNotEqual(sem.query(self.k,['lyrics','evaluation'],'en','all')['matched_roots'],sem.query(self.k,['lyrics','evaluation'],'en','any')['matched_roots'])
        for q in (['unknown'],[],['歌词']*5):
            with self.assertRaises(ValueError):sem.query(self.k,q,'en')
    def test_candidate_input_boundary(self):
        obs={k:v for k,v in fixtures.Runtime().obs().items() if k in ('vocal_pitch','asr_omni')}
        found=available(obs,'c'*64)
        self.assertEqual(set(found),{'pitch_frames','transcript','content_identity'})
        c=claim_conditions(self.k['claims']['K05-CL-VS20@1'],found)
        self.assertEqual(c['missing_candidate_inputs'],['voicing'])
        self.assertEqual(c['reference_conditions'][0]['state'],'INDEPENDENT_REFERENCE_REQUIRED')
        obs['vocal_pitch']['payload']['frames']=[[.5,-440,.1]]
        self.assertNotIn('pitch_frames',available(obs))
        obs['asr_omni']['payload']['segments'][0]['text']=' '
        self.assertNotIn('transcript',available(obs))
    def test_asr_backend_observation_isolation(self):
        obs={'asr_omni':fixtures.Runtime().obs()['asr_omni'],'asr_whisper':{'identity':'b'*64,'payload':{'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','model':'whisper-large-v3','language':'en','time_kind':'decoder_segment_candidate','segments':[]}}}
        self.assertIn('transcript',for_rule(obs,'association_omni','c'*64))
        self.assertNotIn('transcript',for_rule(obs,'association_whisper','c'*64))
    def test_scope_edge_disposition(self):
        r=self.k['claims']['K13-CL-LA13@1']['semantic']['dependency_dispositions'][0]
        self.assertEqual(r['effective'],'REQUIRED_UNCHANGED')
        self.assertIn('COMPARATIVE',r['proposal'])
        self.assertNotIn('K13-CL-LA13@1',sem.query(self.k,['lexical_tone'],'zh')['review_refs'])
    def actual_context(self,db,profile,root):
        src=root/'fixture.wav';src.write_bytes(b'R5 synthetic mock')
        payloads=fixtures.Runtime().payloads(duration=1.)
        f=types.SimpleNamespace(basic=lambda p:payloads['acoustic'],harmonic_structure=lambda p:payloads['harmony_structure'],production=lambda p:payloads['production'])
        x=types.SimpleNamespace(mode='cpu',root=root,date=None,profile=profile,knowledge=self.k,asr=[])
        with patch.dict(sys.modules,{'features':f}),patch('unified.acoustic.probe',return_value={'duration_s':1.,'sample_rate':22050,'channels':1,'codec':'pcm_s16le'}),patch('unified.guard'):
            h=unified.track(db,'fixture',src,root,x,{'cpu_packages':{},'ffmpeg':'fixture'})
        return h,x.last_context_identity
    def test_readonly_replay(self):
        with tempfile.TemporaryDirectory() as td:
            db=unified.open_db(P(td)/'db.sqlite');h='a'*64;profile=lp.load(HERE/'profiles/en.json')
            try:
                h,c=self.actual_context(db,profile,P(td))
                payload=json.loads(db.execute("SELECT payload FROM stage WHERE name='acoustic'").fetchone()[0])
                with db:unified.integrity.bind_source(db,'s',h);db.execute('INSERT INTO completion VALUES(?,?,?)',('s','p',h))
                binding,_,_=replay.snapshot(db,self.k,profile,h,c);pin=replay.digest(binding)
                before=list(db.iterdump())
                result=replay.assess(db,self.k,profile,h,c,pin,[{'status':'INDEPENDENT_VERIFIED'}])
                self.assertEqual(result['acceptedClaims'],0);self.assertEqual(result['ignored_unapproved_receipt_count'],1)
                self.assertEqual(list(db.iterdump()),before)
                with self.assertRaises(ValueError):replay.assess(db,self.k,profile,h,c,'b'*64)
                wrong=profile|{'namespace':'music.other'}
                with self.assertRaises(ValueError):replay.snapshot(db,self.k,wrong,h,c)
                with db:db.execute("UPDATE stage SET payload=? WHERE content_sha=? AND name='acoustic'",(json.dumps(payload|{'x':2}),h))
                with self.assertRaisesRegex(ValueError,'integrity drift'):replay.assess(db,self.k,profile,h,c,pin)
            finally:db.close()
    def test_replay_independent_claim_receipt_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            db=unified.open_db(P(td)/'db.sqlite');h='a'*64;profile=lp.load(HERE/'profiles/en.json')
            try:
                h,ci=self.actual_context(db,profile,P(td))
                binding,_,_=replay.snapshot(db,self.k,profile,h,ci);pin=replay.digest(binding)
                claim='K09-CL-MP16@1';ref=b'independent reference TEST FIXTURE only'
                r={'format':'audio-kg-independent-reference/3','status':'INDEPENDENT_VERIFIED','snapshot_sha256':pin,'stage':'production','claim_ref':claim,'reference_sha256':kr.sha(ref),'reference_conditions':sorted([{'kind':x['kind'],'category':x['category'],'status':'INDEPENDENTLY_CONFIRMED'} for x in self.k['claims'][claim]['semantic']['typed_contract']['reference_dimensions']],key=lambda x:x['kind']),'review_receipt':'SYNTHETIC_TEST_ONLY'}
                raw=kr.canonical(r).encode();before=list(db.iterdump())
                def states(result):return next(x['replay_advisory_states'] for x in result['review']['review_rules'] if x['policy']=='production')
                self.assertEqual(states(replay.assess(db,self.k,profile,h,ci,pin,[(raw,ref)]))[claim],'INSUFFICIENT_EVIDENCE')
                with patch.object(replay,'APPROVED_REPLAY_RECEIPTS',frozenset({kr.sha(raw)})):
                    result=replay.assess(db,self.k,profile,h,ci,pin,[(raw,ref)])
                    self.assertEqual(states(result)[claim],'APPLICABLE')
                    self.assertEqual(states(result)['K09-CL-MP40@1'],'INSUFFICIENT_EVIDENCE')
                    self.assertEqual(states(replay.assess(db,self.k,profile,h,ci,pin,[(raw,b'wrong')]))[claim],'INSUFFICIENT_EVIDENCE')
                    for bad in [r|{'format':'audio-kg-independent-reference/2'},r|{'reference_conditions':r['reference_conditions'][:-1]},r|{'reference_conditions':[dict(x,status='UNKNOWN') for x in r['reference_conditions']]}]:
                        wrong=kr.canonical(bad).encode()
                        with patch.object(replay,'APPROVED_REPLAY_RECEIPTS',frozenset({kr.sha(wrong)})):
                            self.assertEqual(states(replay.assess(db,self.k,profile,h,ci,pin,[(wrong,ref)]))[claim],'INSUFFICIENT_EVIDENCE')
                    self.assertFalse(result['reference_approval']);self.assertEqual(result['acceptedClaims'],0)
                self.assertFalse(replay.APPROVED_REPLAY_RECEIPTS);self.assertEqual(list(db.iterdump()),before)
            finally:db.close()
    def test_legacy_receipt_never_admitted_by_r3(self):
        profile=lp.load(HERE/'profiles/en.json')
        with self.assertRaises(RuntimeError):kr.review(self.k,profile,{}, {},'a'*64,{'acoustic':{'status':'INDEPENDENT_VERIFIED'}})
if __name__=='__main__':unittest.main()
