"""Actual frozen KG + real SQLite/orchestrator with mocked audio dependencies."""
import copy,json,pathlib,tempfile,types,unittest,sys
from unittest.mock import patch
import unified,language_profile as lp
from knowledge_consumption import runtime as kr,replay
from knowledge_consumption.compile_overlay import MY
P=pathlib.Path;HERE=P(__file__).resolve().parent
class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.k=kr.load()
    def profile(self,l):return lp.load(HERE/'profiles'/f'{l}.json')
    def payloads(self,text='test',frames=None,language='en',duration=3.):
        from knowledge_consumption.pitch_summary import summarize
        frames=[[.5,440.,.1]] if frames is None else frames
        notes,windows=summarize(frames,duration)
        stems={n:{'rms':.1,'windows':[{'start_s':0,'end_s':duration,'rms':.1}]} for n in ('vocals','bass','drums','other')}
        return {'acoustic':{'status':'OBSERVATION_ONLY','profile':'music-acoustic-v2','provenance':{k:'fixture' for k in ('ffmpeg','librosa','numpy','scipy')},'source_audio':{'duration_s':duration,'sample_rate':22050,'channels':1,'codec':'pcm_s16le'},'rms_linear':.1,'peak_linear':.2,'decoded_seconds':duration,'analysis_sample_rate':22050,'signal_quality':'ANALYZED','near_full_scale_fraction':0.,'pitch_class_distribution':None,'tempo_candidate_bpm':None,'tonal_candidates':None,'segments':[{'start_s':0.,'end_s':duration,'spectral_centroid_hz_mean':440.,'chroma_distribution':None}],'limitations':['synthetic mock'],'beat_grid_candidate':{'tempo_bpm':None,'times_s':[],'meter':None}},
         'harmony_structure':{'status':'CANDIDATE','chord_windows':[{'start_s':0.,'end_s':1.,'label':None,'similarity':.1,'margin':.01}],'boundary_candidates_s':[],'repetition_pairs':[],'vector':[0.]*40,'embedding_kind':'handcrafted_mfcc_chroma_v1'},
         'production':{'status':'MEASUREMENT_PROXY','crest_factor':2.,'one_second_rms_p10_p90_db':0.,'stereo':None},
         'separation':{'status':'ESTIMATED_STEMS','stems':{n:'a'*64 for n in stems},'duration_s':duration},'arrangement':{'status':'ESTIMATED_STEM_ACTIVITY','stems':stems},
         'vocal_pitch':{'status':'UNVERIFIED_F0_CANDIDATE','frames':frames,'decoded_seconds':duration,'frame_schema':['time_s','hz','rms'],'note_candidates':notes,'windows':windows},
         'asr_omni':{'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','model':'omniASR_CTC_1B_v2','language':'UNCONDITIONED','target_language':lp.language(self.profile(language))['omni'],'time_kind':'input_chunk_only','segments':[{'start':0.,'end':1.,'text':text}]}}
    def obs(self,text='test',frames=None,language='en'):return {k:{'identity':'a'*64,'payload':v} for k,v in self.payloads(text,frames,language).items()}
    def test_method_decisions(self):
        for l in ('my','zh','en','ja'):
            p=self.profile(l)
            self.assertEqual(kr.method_plan(self.k,p,'separation','cpu',[],{})['route'],'METHOD_NOT_ENABLED')
            self.assertEqual(kr.method_plan(self.k,p,'asr_omni','gpu',['omni'],{})['route'],'NEED_PREREQUISITES')
            self.assertEqual(kr.method_plan(self.k,p,'association_omni','gpu',['omni'],self.obs(language=l))['route'],'RUN_BOUNDED_CANDIDATE')
            for text,frames,reason in [(' ',None,'NO_NONEMPTY_TRANSCRIPT'),('x',[],'NO_PITCH_CANDIDATE_FRAMES'),('x',[[2.,440.,.1]],'NO_TEXT_PITCH_OVERLAP')]:
                plan=kr.method_plan(self.k,p,'association_omni','gpu',['omni'],self.obs(text,frames,language=l))
                self.assertEqual(plan['route'],'DEFERRED_MISSING_CANDIDATE_INPUT');self.assertEqual(plan['reason'],reason)
                self.assertFalse(plan['execution_authorized_by_knowledge'])
    def test_missing_method_basis(self):
        d=copy.deepcopy(self.k)
        d["policies"]["association"].remove("K10-CL-EV12@1")
        # Merely having other relevant claims must not authorize this specific method.
        result=kr.method_plan(d,self.profile("en"),"association_omni","gpu",["omni"],self.obs())
        self.assertEqual(result["route"],"NEED_SCOPE")
        self.assertIsNone(result["method"])
        self.assertIn("K10-CL-EV12@1",result["knowledge_basis"])
    def test_bad_inputs(self):
        for frame in [[.5,-440.,.1],[float('nan'),440.,.1],[True,440.,.1]]:
            with self.assertRaises(ValueError):kr.association_inputs({'frames':[frame]},self.payloads()['asr_omni'])
        with self.assertRaises(ValueError):kr.association_inputs({'frames':[]},{'segments':[{'start':3.,'end':1.,'text':'x'}]})
    def test_reference_binding(self):
        h='a'*64;i='b'*64;ref=b'only a synthetic test fixture'
        r={'format':'audio-kg-independent-reference/1','status':'INDEPENDENT_VERIFIED','content_sha':h,'language':'en','stage':'acoustic','stage_identity':i,'reference_kind':'independent_acoustic_reference','reference_sha256':kr.sha(ref),'review_receipt':'TEST_ONLY','claim_refs':['K07-CL-AC05@1'],'verified_vocal_mode':None,'verified_tradition':None}
        raw=kr.canonical(r).encode()
        self.assertIsNone(kr.verified_reference(raw,ref,h,'en','acoustic',i))
        # Synthetic authority only. Real registry remains empty.
        with patch.object(kr,'APPROVED_REFERENCE_DIGESTS',frozenset({kr.sha(raw)})):
            v=kr.verified_reference(raw,ref,h,'en','acoustic',i);self.assertEqual(v,r)
            for args in [(raw,b'wrong',h,'en','acoustic',i),(raw,ref,'c'*64,'en','acoustic',i),(raw,ref,h,'ja','acoustic',i),(raw,ref,h,'en','acoustic','c'*64)]:
                self.assertIsNone(kr.verified_reference(*args))
            s=kr.applicability(self.k,self.profile('en'),'acoustic',h,i,{'raw':raw,'reference_bytes':ref})
            self.assertEqual(s['K07-CL-AC05@1'],'APPLICABLE')
            self.assertEqual(s['K07-CL-AC32@1'],'INSUFFICIENT_EVIDENCE')
        self.assertFalse(kr.APPROVED_REFERENCE_DIGESTS)
        s=kr.applicability(self.k,self.profile('en'),'acoustic',h,i,{'receipt':r,'receipt_sha256':kr.sha(raw)})
        self.assertEqual(s['K07-CL-AC05@1'],'INSUFFICIENT_EVIDENCE')
    def test_invalid_observation_not_committed_or_reused(self):
        with tempfile.TemporaryDirectory() as td:
            db=unified.open_db(P(td)/'db.sqlite');h='a'*64
            try:
                validate=lambda p:kr.validate_observation('acoustic',p)
                with self.assertRaisesRegex(ValueError,'status'):
                    unified.stage(db,'s',h,'acoustic',{},lambda:{'status':'HUMAN_VERIFIED'},validator=validate)
                self.assertEqual(db.execute('SELECT count(*) FROM stage').fetchone()[0],0)
                unified.stage(db,'s',h,'acoustic',{},lambda:{'status':'HUMAN_VERIFIED'})
                with self.assertRaisesRegex(ValueError,'status'):
                    unified.stage(db,'s',h,'acoustic',{},lambda:{'status':'OBSERVATION_ONLY'},validator=validate)
                self.assertEqual(db.execute('SELECT status FROM attempt WHERE source_id=? AND stage=?',('s','acoustic')).fetchone()[0],'FAILED')
            finally:db.close()
    def test_measurement_binding(self):
        with tempfile.TemporaryDirectory() as td:
            db=unified.open_db(P(td)/'db.sqlite');h='a'*64
            v,key=unified.stage(db,'fixture',h,'acoustic',{},lambda:self.payloads()['acoustic'])
            self.assertEqual(kr.from_db(db,h,{'acoustic':{'identity':key,'payload':v}})['acoustic']['payload'],v)
            with self.assertRaisesRegex(ValueError,'drift'):kr.from_db(db,h,{'acoustic':{'identity':key,'payload':{'status':'MEASUREMENT_PROXY'}}})
            with self.assertRaisesRegex(ValueError,'binding missing'):kr.from_db(db,'b'*64,{'acoustic':{'identity':key,'payload':v}})
            bad,key2=unified.stage(db,'fixture',h,'acoustic',{'variant':2},lambda:{'status':'HUMAN_VERIFIED'})
            with self.assertRaisesRegex(ValueError,'status'):kr.from_db(db,h,{'acoustic':{'identity':key2,'payload':bad}})
            db.close()
    def test_actual_cpu_orchestration_4_languages(self):
        for l in ('my','zh','en','ja'):
            with self.subTest(language=l),tempfile.TemporaryDirectory() as td:
                root=P(td);src=root/'fixture.wav';src.write_bytes(b'synthetic fixture')
                x=types.SimpleNamespace(mode='cpu',root=root,date=None,profile=self.profile(l),knowledge=self.k,asr=[])
                db=unified.open_db(root/'db.sqlite')
                f=types.SimpleNamespace(basic=lambda p:self.payloads(duration=1.)['acoustic'],harmonic_structure=lambda p:self.payloads()['harmony_structure'],production=lambda p:self.payloads()['production'])
                with patch.dict(sys.modules,{'features':f}),patch('unified.acoustic.probe',return_value={'duration_s':1.,'sample_rate':22050,'channels':1,'codec':'pcm_s16le'}),patch('unified.guard'):
                    h=unified.track(db,'fixture',src,root,x,{'cpu_packages':{},'ffmpeg':'fixture'})
                row=json.loads(db.execute("SELECT payload FROM stage WHERE content_sha=? AND name='knowledge_context'",(h,)).fetchone()[0])
                self.assertEqual(row['language'],l);self.assertEqual(row['acceptedClaims'],0)
                self.assertEqual(set(row['method_plans']),{'acoustic','harmony_structure','production'})
                self.assertTrue(all(p['route']=='RUN_BOUNDED_CANDIDATE' for p in row['method_plans'].values()))
                for rule in row['review_rules']:
                    if l!='my':self.assertFalse(MY&set(rule['review_refs']))
                    self.assertFalse(rule['reference_verified'])
                    if rule['observation_stage']:self.assertTrue(db.execute('SELECT 1 FROM stage WHERE content_sha=? AND name=? AND identity=?',(h,rule['observation_stage'],rule['stage_identity'])).fetchone())
                db.close()
    def test_mock_gpu_actual_deferral(self):
        for l,text,frames,reason in [('my','မြန်မာ',[],'NO_PITCH_CANDIDATE_FRAMES'),('zh','中文',[[.5,440.,.1]],None),('en','',None,'NO_NONEMPTY_TRANSCRIPT'),('ja','日本語',[[2.,440.,.1]],'NO_TEXT_PITCH_OVERLAP')]:
            with self.subTest(language=l),tempfile.TemporaryDirectory() as td:
                root=P(td);src=root/'fixture.wav';src.write_bytes(b'fixture');payload=self.payloads(text,frames,l);payload['acoustic']['decoded_seconds']=3.
                x=types.SimpleNamespace(mode='gpu',root=root,date='fixture',profile=self.profile(l),knowledge=self.k,asr=['omni'],gpu_root=root,omni_root=root)
                db=unified.open_db(root/'db.sqlite');calls=[]
                def associate(*args,**kwargs):calls.append(kwargs['language']);return {'status':'CHUNK_ASSOCIATION_ONLY','segments':[{'start_s':0.,'end_s':1.,'text_codepoint_count':len(text),'language_declared':l,'pitch_samples':1,'median_hz':440.,'span_semitones':0.}],'syllable_alignment':None}
                f=types.SimpleNamespace(basic=lambda p:payload['acoustic'],harmonic_structure=lambda p:payload['harmony_structure'],production=lambda p:payload['production'],arrangement=lambda p:payload['arrangement'],pitch=lambda p:payload['vocal_pitch'],link_text_pitch=associate)
                def worker(py,action,modelroot,src,dst,runroot,day,profile):
                    if action=='separate':
                        d=dst/'955717e8'/'track';d.mkdir(parents=True)
                        for stem in ('vocals','bass','drums','other'):(d/(stem+'.wav')).write_bytes(stem.encode())
                    else:
                        tr=payload['asr_omni']|{'model':'omniASR_CTC_1B_v2','language':'UNCONDITIONED','target_language':lp.language(profile)['omni']}
                        dst.write_text(json.dumps(tr))
                with patch.dict(sys.modules,{'features':f}),patch('unified.acoustic.probe',return_value={'duration_s':3.,'sample_rate':22050,'channels':1,'codec':'pcm_s16le'}),patch('unified.guard'),patch('unified.transcode'),patch('unified.worker',side_effect=worker):
                    h=unified.track(db,'fixture',src,root,x,{'cpu_packages':{},'ffmpeg':'fixture','models':{'demucs_whisper_receipt':'d','omni_receipt':'o'}})
                a=json.loads(db.execute("SELECT payload FROM stage WHERE content_sha=? AND name='association_omni'",(h,)).fetchone()[0])
                self.assertEqual(a['status'],'DEFERRED_MISSING_CANDIDATE_INPUT' if reason else 'CHUNK_ASSOCIATION_ONLY')
                self.assertEqual(calls,[] if reason else [l])
                if reason:self.assertEqual(a['reason'],reason)
                binding,_,_=replay.snapshot(db,self.k,x.profile,h,x.last_context_identity)
                self.assertEqual(replay.assess(db,self.k,x.profile,h,x.last_context_identity,replay.digest(binding))['acceptedClaims'],0)
                db.close()
    def test_exact_overlay(self):
        self.assertEqual(len(self.k['claims']),44)
        self.assertTrue(all(c['annotation']['facets'] and c['annotation']['tasks'] for c in self.k['claims'].values()))
        d=copy.deepcopy(self.k);d['claims']['K13-CL-LA02@1']['requires']=['unknown']
        with self.assertRaises(ValueError):kr.validate_overlay(d)
if __name__=='__main__':unittest.main()
