"""Independent-shaped builder regression cases for the three R6 residual P1s."""
import copy,json,pathlib,tempfile,types,sys,unittest
from unittest.mock import patch
import unified,language_profile as lp,test_knowledge_runtime as fixtures
from knowledge_consumption import integrity,observation,targets,runtime as kr,replay
from knowledge_consumption.conditions import available,for_rule
from knowledge_consumption.discovery import resolve_roots
P=pathlib.Path
class R7(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.k=kr.load()
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=P(self.t.name);self.db=unified.open_db(self.root/'db.sqlite')
        self.profile=lp.load(P('profiles/en.json'));self.cfg={'cpu_packages':{},'ffmpeg':'fixture'}
        self.src=self.root/'fixture.wav';self.src.write_bytes(b'R7 fixture')
        self.x=types.SimpleNamespace(mode='cpu',root=self.root,date=None,profile=self.profile,knowledge=self.k,asr=[])
        self.payload=fixtures.Runtime().payloads(duration=1.);self.calls=[]
        def f(name):
            def measure(p):
                self.calls.append(name);return copy.deepcopy(self.payload[name])
            return measure
        self.features=types.SimpleNamespace(basic=f('acoustic'),harmonic_structure=f('harmony_structure'),production=f('production'))
    def tearDown(self):self.db.close();self.t.cleanup()
    def track(self,source='s'):
        with patch.dict(sys.modules,{'features':self.features}),patch('unified.guard'),patch('unified.acoustic.probe',return_value={'duration_s':1.,'sample_rate':22050,'channels':1,'codec':'pcm_s16le'}):
            return unified.track(self.db,source,self.src,self.root,self.x,self.cfg)
    def tamper(self,name,mutate,origin=False):
        h,i,p,inputs,source=self.db.execute("SELECT s.content_sha,s.identity,s.payload,b.inputs,o.source_id FROM stage s JOIN stage_binding b USING(content_sha,name,identity) JOIN stage_origin o USING(content_sha,name,identity) WHERE s.name=?",(name,)).fetchone()
        p=json.loads(p);mutate(p);inputs=json.loads(inputs)
        with self.db:
            self.db.execute("UPDATE stage SET payload=? WHERE content_sha=? AND name=? AND identity=?",(integrity.canonical(p),h,name,i))
            self.db.execute("UPDATE stage_binding SET payload_sha256=? WHERE content_sha=? AND name=? AND identity=?",(integrity.digest(p),h,name,i))
            if origin:self.db.execute("UPDATE stage_origin SET receipt_sha256=? WHERE content_sha=? AND name=? AND identity=?",(integrity.origin_digest(h,name,i,source,inputs,p),h,name,i))
    def test_local_two_row_reanchor_and_cross_source(self):
        h=self.track();ci=self.x.last_context_identity;pid=unified.identity('plan',self.cfg)
        with self.db:
            self.db.execute("INSERT INTO completion VALUES(?,?,?)",('s',pid,h));self.db.execute("INSERT INTO completion_binding VALUES(?,?,?,?)",('s',pid,h,ci))
        self.assertEqual(self.track('other'),h);self.assertEqual(ci,self.x.last_context_identity)
        self.assertEqual(self.calls,['acoustic','harmony_structure','production'])
        self.tamper('production',lambda p:p.update(one_second_rms_p10_p90_db=99.))
        for source in ('s','other','third'):
            with self.assertRaisesRegex(ValueError,'original write receipt'):self.track(source)
        with self.assertRaises(ValueError):replay.snapshot(self.db,self.k,self.profile,h,ci)
        with self.assertRaises(ValueError):unified.verify_completion(self.db,'s',pid,self.k,self.profile,'cpu',[],self.cfg)
        self.assertEqual(self.db.execute("SELECT count(*) FROM stage WHERE name='knowledge_context'").fetchone()[0],1)
    def test_history_conflict_even_if_origin_changed(self):
        self.track();self.tamper('production',lambda p:p.update(one_second_rms_p10_p90_db=99.),True)
        with self.assertRaisesRegex(ValueError,'historical measurement drift'):self.track('new')
        self.assertEqual(self.db.execute("SELECT count(*) FROM stage WHERE name='knowledge_context'").fetchone()[0],1)
    def test_partial_original_write_and_source_drift(self):
        original=self.features.production
        def fail(p):raise RuntimeError('synthetic partial failure')
        self.features.production=fail
        with self.assertRaises(RuntimeError):self.track()
        self.features.production=original
        self.assertEqual(self.db.execute("SELECT count(*) FROM stage_origin").fetchone()[0],2)
        self.assertEqual(self.track('same-content'),unified.acoustic.digest(self.src))
        self.src.write_bytes(b'different')
        with self.assertRaisesRegex(ValueError,'source content drift'):self.track()
    def test_partial_two_row_reanchor_rejected(self):
        def fail(p):raise RuntimeError('partial')
        self.features.production=fail
        with self.assertRaises(RuntimeError):self.track()
        self.tamper('acoustic',lambda p:p.update(near_full_scale_fraction=.1))
        with self.assertRaisesRegex(ValueError,'original write receipt'):self.track('new')
    def test_missing_receipt_rejects_legacy(self):
        self.track()
        with self.db:self.db.execute("DELETE FROM stage_origin WHERE name='acoustic'")
        with self.assertRaisesRegex(ValueError,'write receipt'):self.track()
    def test_acoustic_bad_schema_actual_write(self):
        self.payload['acoustic'].update(signal_quality='FABRICATED',tempo_candidate_bpm=-999,analysis_sample_rate=-1,tonal_candidates={'bad':True})
        with self.assertRaises(ValueError):self.track()
        self.assertEqual(self.db.execute("SELECT count(*) FROM stage").fetchone()[0],0)
    def test_schema_adversarial_matrix(self):
        good=fixtures.Runtime().payloads()
        mutations=[
          ('acoustic',{'signal_quality':'FABRICATED'}),('acoustic',{'tempo_candidate_bpm':-999}),
          ('acoustic',{'analysis_sample_rate':-1}),('acoustic',{'tonal_candidates':{'bad':True}}),
          ('acoustic',{'rms_linear':0.,'peak_linear':0.}),('acoustic',{'beat_grid_candidate':{'tempo_bpm':None,'times_s':[.1],'meter':None}}),
          ('harmony_structure',{'status':'NEAR_SILENCE'}),('harmony_structure',{'chord_windows':[{'start_s':0,'end_s':1,'similarity':.8,'margin':.1}]}),
          ('production',{'crest_factor':-2}),('production',{'stereo':{'left_rms':0,'right_rms':0,'correlation':None,'side_to_mid_energy':-1}}),
          ('vocal_pitch',{'note_candidates':[{'start_s':.1,'end_s':.2,'midi':127,'frames':999}]}),
          ('vocal_pitch',{'windows':[{'start_s':0,'end_s':1,'median_hz':440.,'samples':999,'span_semitones':0.}]}),
          ('vocal_pitch',{'frames':[[.5,440.,0.]]}),('vocal_pitch',{'frames':[[.5,440.,float('nan')]]}),
          ('asr_omni',{'time_kind':'FAKE_WORD_ALIGNMENT'}),('asr_omni',{'segments':[{'start':0,'end':1,'text':'bad','status':'FAILED'}]}),
          ('asr_omni',{'segments':[{'start':0,'end':1,'text':'bad','status':'SKIPPED_SHORT_OR_SILENT'}]}),('asr_omni',{'target_language':'jpn_Jpan'}),
          ('arrangement',{'stems':{}})]
        for n,update in mutations:
            with self.subTest(n=n,update=update):
                p=good[n]|update
                with self.assertRaises(ValueError):kr.validate_observation(n,p,self.profile,3.)
                self.assertEqual(available({n:{'identity':'a'*64,'payload':p}},profile=self.profile),{})
        # Correct empty candidate is not a fabricated result.
        empty=fixtures.Runtime().payloads(text='',frames=[])
        for n in ('vocal_pitch','asr_omni'):kr.validate_observation(n,empty[n],self.profile,3.)
        self.assertNotIn('transcript',available({'asr_omni':{'identity':'a'*64,'payload':empty['asr_omni']}},profile=self.profile))
    def test_cross_stage_values_and_silence_route(self):
        self.payload['acoustic'].update(rms_linear=0.,peak_linear=0.,signal_quality='NEAR_SILENCE',segments=[])
        self.payload['production'].update(crest_factor=None,one_second_rms_p10_p90_db=None)
        h=self.track()
        self.assertEqual(self.calls,['acoustic','production'])
        b,ctx,_=replay.snapshot(self.db,self.k,self.profile,h,self.x.last_context_identity)
        self.assertEqual(ctx['method_plans']['harmony_structure']['route'],'SKIP_KNOWN_SILENCE')
        self.assertEqual(replay.assess(self.db,self.k,self.profile,h,self.x.last_context_identity,replay.digest(b))['acceptedClaims'],0)
    def test_unsupported_goal_changes_actual_method(self):
        self.x.profile=lp.validate(self.profile|{'analysis_targets':{'harmony_structure':'native_tuning'}})
        with self.assertRaisesRegex(ValueError,'NEED_UNSUPPORTED_TARGET'):self.track()
        self.assertEqual(self.calls,[])
        self.assertFalse(self.db.execute("SELECT 1 FROM stage WHERE name='harmony_structure'").fetchone())
    def test_44_goal_matrix_and_invalid_binding(self):
        from knowledge_consumption.conditions import available
        found=available(fixtures.Runtime().obs(),'a'*64,profile=self.profile)
        self.assertEqual(set(targets.GOALS),set(self.k['claims']))
        for ref,c in self.k['claims'].items():
            g=c['semantic']['goal_contract']
            self.assertTrue(g['verification_target'] and g['scope_discriminator'] and g['conditions'])
            for language in ('my','zh','en','ja'):
                scope=resolve_roots(self.k,[ref],language)['claim_states'][ref]
                for observed in ({},found,{k:[] for k in g['candidate_proxies']}):
                    for goal in ('COLLECT_CANDIDATE','VERIFY_TARGET','SYMBOLIC','CHECK_AUTHORIZATION'):
                        r=targets.evaluate(c,goal,observed,language,scope,'gpu',['omni'])
                        self.assertEqual(r['acceptedClaims'],0);self.assertFalse(r['dispatch_authorized'])
                        if scope=='NOT_APPLICABLE':self.assertEqual(r['route'],'OUT_OF_SCOPE')
                        elif goal=='VERIFY_TARGET' and not g['comparison_only']:self.assertEqual(r['route'],'NEED_INDEPENDENT_TARGET_EVIDENCE')
                        elif goal=='COLLECT_CANDIDATE' and not g['comparison_only'] and g['candidate_proxies'] and observed and all(not v for v in observed.values()):self.assertEqual(r['route'],'INVALID_CANDIDATE_BINDING')
        ref='K10-CL-EV12@1';c=self.k['claims'][ref]
        self.assertEqual(targets.evaluate(c,'COLLECT_CANDIDATE',found,'en','INSUFFICIENT_EVIDENCE','gpu',['omni'])['route'],'CANDIDATE_AVAILABLE_NOT_VERIFIED')
        self.assertEqual(targets.evaluate(c,'VERIFY_TARGET',found,'en','INSUFFICIENT_EVIDENCE','gpu',['omni'])['route'],'NEED_INDEPENDENT_TARGET_EVIDENCE')
        self.assertEqual(targets.evaluate(c,'COLLECT_CANDIDATE',{},'en','INSUFFICIENT_EVIDENCE','cpu',[])['route'],'DEFER_RESOURCE_UNAVAILABLE')
        self.assertEqual(targets.evaluate(c,'COLLECT_CANDIDATE',{},'en','INSUFFICIENT_EVIDENCE','gpu',['omni'])['route'],'REQUEST_BOUNDED_MEASUREMENT')
    def test_target_variant_reference_separation(self):
        found=available(fixtures.Runtime().obs(),'a'*64,profile=self.profile)
        for ref,c in self.k['claims'].items():
            for variant,expected in c['semantic']['goal_contract']['verification_variants'].items():
                r=targets.evaluate(c,'VERIFY_TARGET',found,'en','INSUFFICIENT_EVIDENCE','gpu',['omni'],variant=variant)
                self.assertEqual({x['kind'] for x in r['conditions'] if x.get('reason')=='INDEPENDENT_OR_UNIMPLEMENTED'},set(expected))
                self.assertEqual(r['route'],'NEED_INDEPENDENT_TARGET_EVIDENCE')
        c=self.k['claims']['K10-CL-EV12@1']
        text=targets.evaluate(c,'VERIFY_TARGET',found,'en','INSUFFICIENT_EVIDENCE','gpu',['omni'],variant='text_accuracy')
        self.assertNotIn('export_authorization',{x['kind'] for x in text['conditions']})
        export=targets.evaluate(c,'VERIFY_TARGET',found,'en','INSUFFICIENT_EVIDENCE','gpu',['omni'],variant='editable_export')
        self.assertIn('export_authorization',{x['kind'] for x in export['conditions']})
    def test_symbolic_positive_negative_unknown(self):
        cases=[
          ('K01-CL-02-04-01@1',{'f1':220,'f2':440,'unit':'Hz'},1200,{'f1':220,'f2':440,'unit':'bananas'}),
          ('K01-CL-02-04-02@1',{'f1':220,'cents':1200,'unit':'Hz'},440,{'f1':0,'cents':1200,'unit':'Hz'}),
          ('K01-CL-05-11-01@1',{'root_pc':0,'pitch_classes':[4,7,0],'model':'WESTERN_12TET_TERTIAN'},'MAJOR_TRIAD',{'root_pc':0,'pitch_classes':[4,7,0],'model':'UNKNOWN'}),
          ('K07-CL-AC05@1',{'fundamental_hz':220,'component_hz':660,'tolerance_ratio':.001},3,{'fundamental_hz':0,'component_hz':660,'tolerance_ratio':.001})]
        for ref,good,v,bad in cases:
            c=self.k['claims'][ref]
            def evaluate(x):return targets.evaluate(c,'SYMBOLIC',{},'en','INSUFFICIENT_EVIDENCE','cpu',[],x)
            self.assertEqual(evaluate(None)['route'],'NEED_SYMBOLIC_VALUES')
            r=evaluate(good);self.assertEqual(r['route'],'SYMBOLIC_RESULT_ONLY')
            if isinstance(v,int):self.assertAlmostEqual(r['result']['value'],v)
            else:self.assertEqual(r['result']['value'],v)
            self.assertEqual(evaluate(bad)['route'],'INVALID_SYMBOLIC_PREMISE')
        self.assertEqual(targets.symbolic('K07-CL-AC05@1',{'fundamental_hz':220,'component_hz':650,'tolerance_ratio':0})['value'],None)
if __name__=='__main__':unittest.main()
