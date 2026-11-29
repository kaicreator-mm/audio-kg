import copy,json,pathlib,tempfile,types,unittest,sys
from unittest.mock import patch
import unified,language_profile as lp,test_knowledge_runtime as fixtures
from knowledge_consumption import runtime as kr,replay,predicates,semantic,integrity
from knowledge_consumption.conditions import available
P=pathlib.Path
class R5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.k=kr.load()
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=P(self.t.name);self.db=unified.open_db(self.root/'db.sqlite');self.profile=lp.load(P('profiles/en.json'))
        self.x=types.SimpleNamespace(mode='cpu',root=self.root,date=None,profile=self.profile,knowledge=self.k,asr=[])
        self.cfg={'cpu_packages':{},'ffmpeg':'fixture'};self.pid=unified.identity('plan',self.cfg)
        self.src=self.root/'fixture.wav';self.src.write_bytes(b'synthetic R5')
        self.payload=fixtures.Runtime().payloads(duration=1.);self.f=types.SimpleNamespace(basic=lambda p:self.payload['acoustic'],harmonic_structure=lambda p:self.payload['harmony_structure'],production=lambda p:self.payload['production'])
    def tearDown(self):self.db.close();self.t.cleanup()
    def track(self):
        with patch.dict(sys.modules,{'features':self.f}),patch('unified.acoustic.probe',return_value={'duration_s':1.,'sample_rate':22050,'channels':1,'codec':'pcm_s16le'}),patch('unified.guard'):
            return unified.track(self.db,'fixture',self.src,self.root,self.x,self.cfg)
    def test_context_cache_and_completion(self):
        h=self.track();i=self.x.last_context_identity
        self.assertEqual(self.track(),h);self.assertEqual(self.x.last_context_identity,i)
        self.assertEqual(self.db.execute("SELECT status FROM attempt WHERE stage='knowledge_context'").fetchone()[0],'REUSED')
        with self.db:
            self.db.execute("INSERT INTO completion VALUES(?,?,?)",('fixture',self.pid,h));self.db.execute("INSERT INTO completion_binding VALUES(?,?,?,?)",('fixture',self.pid,h,i))
        self.assertTrue(unified.verify_completion(self.db,'fixture',self.pid,self.k,self.profile,'cpu',[],self.cfg))
        p=json.loads(self.db.execute("SELECT payload FROM stage WHERE name='knowledge_context'").fetchone()[0]);p.update(acceptedClaims=1,status='HUMAN_VERIFIED')
        with self.db:self.db.execute("UPDATE stage SET payload=? WHERE name='knowledge_context'",(json.dumps(p),))
        with self.assertRaises(ValueError):self.track()
        with self.assertRaises(ValueError):unified.verify_completion(self.db,'fixture',self.pid,self.k,self.profile,'cpu',[],self.cfg)
        # Even rewriting companion digest cannot make the semantic forgery legitimate.
        with self.db:self.db.execute("UPDATE stage_binding SET payload_sha256=? WHERE name='knowledge_context'",(integrity.digest(p),))
        with self.assertRaises(ValueError):self.track()
        with self.assertRaises(ValueError):replay.snapshot(self.db,self.k,self.profile,h,i)
    def test_replay_original_profile_and_measurement(self):
        h=self.track();i=self.x.last_context_identity
        b,_,_=replay.snapshot(self.db,self.k,self.profile,h,i);pin=replay.digest(b)
        before=list(self.db.iterdump())
        self.assertEqual(replay.assess(self.db,self.k,self.profile,h,i,pin)['acceptedClaims'],0)
        self.assertEqual(before,list(self.db.iterdump()))
        other=lp.validate(self.profile|{'id':'different','remote':'different:corpus','asr_backends':[]})
        with self.assertRaisesRegex(ValueError,'profile binding'):replay.snapshot(self.db,self.k,other,h,i)
        p=json.loads(self.db.execute("SELECT payload FROM stage WHERE name='production'").fetchone()[0]);p['crest_factor']=-2
        with self.db:self.db.execute("UPDATE stage SET payload=? WHERE name='production'",(json.dumps(p),))
        with self.assertRaises(ValueError):replay.snapshot(self.db,self.k,self.profile,h,i)
        with self.db:self.db.execute("UPDATE stage_binding SET payload_sha256=? WHERE name='production'",(integrity.digest(p),))
        with self.assertRaises(ValueError):replay.snapshot(self.db,self.k,self.profile,h,i)
    def test_legacy_context_missing_binding(self):
        h=self.track();i=self.x.last_context_identity
        with self.db:self.db.execute("DELETE FROM stage_binding WHERE name='knowledge_context'")
        with self.assertRaisesRegex(ValueError,'binding missing'):replay.snapshot(self.db,self.k,self.profile,h,i)
    def test_bad_stage_observations(self):
        valid=fixtures.Runtime().payloads()
        for name,p in valid.items():kr.validate_observation(name,p,self.profile)
        for name,p in [('vocal_pitch',valid['vocal_pitch']|{'frames':[[.5,440,0]]}),('vocal_pitch',valid['vocal_pitch']|{'frames':[[.5,1500,.1]]}),('asr_omni',valid['asr_omni']|{'target_language':'jpn_Jpan'}),('asr_omni',valid['asr_omni']|{'model':'whisper-large-v3'}),('production',valid['production']|{'crest_factor':-2}),('production',valid['production']|{'crest_factor':True}),('arrangement',valid['arrangement']|{'stems':{}}),('harmony_structure',valid['harmony_structure']|{'status':'NEAR_SILENCE','chord_windows':[{'start_s':0,'end_s':1,'label':'C:maj'}]}),('harmony_structure',valid['harmony_structure']|{'chord_windows':[{'start_s':0,'end_s':1}]})]:
            with self.subTest(name=name,p=p),self.assertRaises(ValueError):kr.validate_observation(name,p,self.profile)
        self.assertNotIn('pitch_frames',available({'vocal_pitch':{'identity':'a'*64,'payload':{'frames':[[.5,440,0]]}}}))
        self.assertNotIn('level_proxies',available({'production':{'identity':'a'*64,'payload':{'crest_factor':-2}}}))
        self.assertNotIn('chord_candidates',available({'harmony_structure':{'identity':'a'*64,'payload':{'chord_windows':[{'start_s':0,'end_s':1}]}}}))
    def test_association_source_binding(self):
        p={'status':'CHUNK_ASSOCIATION_ONLY','segments':[{'start_s':0.,'end_s':1.,'text_codepoint_count':1,'language_declared':'en','pitch_samples':1,'median_hz':440.,'span_semitones':0.}],'syllable_alignment':None}
        obs={'vocal_pitch':{'payload':{'frames':[[.5,440.,.1]]}},'asr_omni':{'payload':{'segments':[{'start':0.,'end':1.,'text':'x'}]}}}
        kr.observation.validate_association_sources('association_omni',p,obs)
        for k,v in [('pitch_samples',2),('text_codepoint_count',2),('median_hz',441.),('span_semitones',1.)]:
            bad=copy.deepcopy(p);bad['segments'][0][k]=v
            with self.assertRaises(ValueError):kr.observation.validate_association_sources('association_omni',bad,obs)
    def test_typed_decisions_and_symbolic(self):
        k=self.k['claims'];self.assertEqual(set(k),set(predicates.CONTRACTS))
        for i,c in k.items():
            t=c['semantic']['typed_contract'];self.assertFalse(t['sufficient_for_fact']);self.assertEqual(t['execution_authority'],'NONE')
            self.assertEqual([x['kind'] for x in t['candidate_inputs']],c['semantic']['candidate_inputs'])
            self.assertGreater(len(t['reference_dimensions']),1)
            self.assertEqual([x['to'] for x in t['proposed_edges']],[e['to'] for e in c['required_edges']])
        c=k['K10-CL-EV12@1'];cpu=predicates.decide(c,{},'cpu',[],'INSUFFICIENT_EVIDENCE');gpu=predicates.decide(c,{},'gpu',['omni'],'INSUFFICIENT_EVIDENCE')
        self.assertEqual(cpu['supplemental_actions'][0]['route'],'DEFER_UNAVAILABLE_OR_REQUEST_INDEPENDENT_REFERENCE')
        self.assertEqual(gpu['supplemental_actions'][0]['route'],'REQUEST_BOUNDED_MEASUREMENT')
        self.assertEqual(predicates.decide(c,{},'gpu',['omni'],'INSUFFICIENT_EVIDENCE',['asr_omni'])['supplemental_actions'][0]['route'],'REVIEW_EMPTY_CANDIDATE_OR_REQUEST_REFERENCE')
        self.assertEqual(predicates.decide(c,available(fixtures.Runtime().obs()),'gpu',['omni'],'INSUFFICIENT_EVIDENCE')['route'],'NEED_INDEPENDENT_REFERENCE')
        self.assertEqual(predicates.decide(k['K13-CL-LA02@1'],{},'gpu',['omni'],'INSUFFICIENT_EVIDENCE')['route'],'COMPARATIVE_CONTEXT_ONLY')
        self.assertEqual(predicates.decide(c,{},'gpu',['omni'],'NOT_APPLICABLE')['route'],'OUT_OF_SCOPE')
        self.assertAlmostEqual(predicates.compute_cents('K01-CL-02-04-01@1',{'f1':220,'f2':440,'unit':'Hz'})['value'],1200)
        self.assertAlmostEqual(predicates.compute_cents('K01-CL-02-04-02@1',{'f1':220,'cents':1200,'unit':'Hz'})['value'],440)
        for f in (0,-1,True,float('nan')):
            with self.assertRaises(ValueError):predicates.compute_cents('K01-CL-02-04-01@1',{'f1':f,'f2':440,'unit':'Hz'})
        self.assertEqual(set(semantic.query(self.k,['数据流'],'en')['matched_roots']),{'K15-CL-GV20@1','K15-CL-GV21@1'})
if __name__=='__main__':unittest.main()
