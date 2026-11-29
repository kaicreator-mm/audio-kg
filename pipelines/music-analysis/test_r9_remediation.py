"""Regression of R8 concrete findings, actual track and same-overlay replay.
No audio model calls; synthetic or injected candidates only.
"""
import copy,json,pathlib,sys,unittest
from unittest.mock import patch
import test_r7_remediation as r7
import test_knowledge_runtime as fixtures
import unified,language_profile as lp
from knowledge_consumption import runtime as kr,replay,integrity,targets,request_plan
from knowledge_consumption.conditions import available
class R9(unittest.TestCase):
    def setUp(self):
        self.f=r7.R7();self.f.k=kr.load();self.f.setUp()
        self.addCleanup(self.f.tearDown)
    def complete(self,source='s'):
        f=self.f;h=f.track(source);ci=f.x.last_context_identity;pid=unified.identity('plan',f.cfg)
        with f.db:
            f.db.execute('INSERT INTO completion VALUES(?,?,?)',(source,pid,h))
            f.db.execute('INSERT INTO completion_binding VALUES(?,?,?,?)',(source,pid,h,ci))
        return h,ci,pid
    def check_source_rejected(self,h,ci,pid):
        f=self.f
        with self.assertRaisesRegex(ValueError,'source content drift'):replay.snapshot(f.db,f.k,f.profile,h,ci)
        with self.assertRaisesRegex(ValueError,'source content drift'):unified.verify_completion(f.db,'s',pid,f.k,f.profile,'cpu',[],f.cfg)
        row=f.db.execute("SELECT identity,payload FROM stage WHERE name='acoustic' AND content_sha=?",(h,)).fetchone()
        with self.assertRaisesRegex(ValueError,'source content drift'):kr.from_db(f.db,h,{'acoustic':{'identity':row[0],'payload':json.loads(row[1])}},f.profile,1.)
        with self.assertRaisesRegex(ValueError,'source content drift'):f.track('s')
        with self.assertRaisesRegex(ValueError,'source content drift'):f.track('different-source')
        f.src.write_bytes(b'different content')
        with self.assertRaisesRegex(ValueError,'source content drift'):f.track('s')
        self.assertEqual(f.db.execute("SELECT count(*) FROM stage WHERE name='knowledge_context'").fetchone()[0],1)
    def test_deleted_source_cannot_reanchor(self):
        h,ci,pid=self.complete()
        with self.f.db:self.f.db.execute("DELETE FROM source WHERE source_id='s'")
        self.check_source_rejected(h,ci,pid)
    def test_changed_source_cannot_reanchor(self):
        h,ci,pid=self.complete()
        with self.f.db:self.f.db.execute("UPDATE source SET content_sha=? WHERE source_id='s'",('a'*64,))
        self.check_source_rejected(h,ci,pid)
    def test_reused_source_original_binding(self):
        f=self.f;h,ci,pid=self.complete()
        self.assertEqual(f.track('reuse'),h)
        self.assertEqual(f.x.last_context_identity,ci)
        with f.db:f.db.execute("DELETE FROM source WHERE source_id='reuse'")
        with self.assertRaisesRegex(ValueError,'source content drift'):replay.snapshot(f.db,f.k,f.profile,h,ci)
        f.src.write_bytes(b'different content')
        with self.assertRaisesRegex(ValueError,'source content drift'):f.track('reuse')
        self.assertNotEqual(f.track('fresh-source'),h)
    def test_missing_original_source_receipt(self):
        h,ci,pid=self.complete()
        with self.f.db:self.f.db.execute("DELETE FROM source_origin WHERE source_id='s'")
        self.check_source_rejected(h,ci,pid)
    def test_producer_chord_vocabulary_actual_track(self):
        f=self.f;f.payload['harmony_structure']['chord_windows']=[{'start_s':0.,'end_s':1.,'label':'E#:maj','similarity':.9,'margin':.1}]
        with self.assertRaisesRegex(ValueError,'chord window'):f.track()
        self.assertIsNone(f.db.execute("SELECT 1 FROM stage WHERE name='harmony_structure'").fetchone())
        for label in ('B#:min','A#:maj','C#:min','F:maj'):
            p=copy.deepcopy(f.payload['harmony_structure']);p['chord_windows'][0]['label']=label
            if label=='B#:min':
                with self.assertRaises(ValueError):kr.validate_observation('harmony_structure',p,f.profile,1.)
            else:kr.validate_observation('harmony_structure',p,f.profile,1.)
        f.payload['harmony_structure']['chord_windows'][0]['label']='F:maj'
        h,ci,pid=self.complete()
        self.assertTrue(unified.verify_completion(f.db,'s',pid,f.k,f.profile,'cpu',[],f.cfg))
    def test_probe_metadata_new_write_and_read(self):
        f=self.f;f.payload['acoustic']['source_audio'].update(sample_rate=44100,codec='fabricated')
        with self.assertRaisesRegex(ValueError,'source probe metadata drift'):f.track()
        self.assertEqual(f.db.execute('SELECT count(*) FROM stage').fetchone()[0],0)
        f.payload['acoustic']['source_audio'].update(sample_rate=22050,codec='pcm_s16le')
        h,ci,pid=self.complete()
        row=f.db.execute("SELECT identity,payload FROM stage WHERE name='acoustic'").fetchone()
        self.assertEqual(kr.from_db(f.db,h,{'acoustic':{'identity':row[0],'payload':json.loads(row[1])}},f.profile,1.)['acoustic']['payload']['source_audio'],f.payload['acoustic']['source_audio'])
        # Even if both mutable digest and stage origin are rewritten, the persisted
        # input probe and original context must not accept the different source.
        f.tamper('acoustic',lambda p:p['source_audio'].update(sample_rate=48000),True)
        updated=f.db.execute("SELECT identity,payload FROM stage WHERE name='acoustic'").fetchone()
        with self.assertRaisesRegex(ValueError,'source probe metadata drift'):
            kr.from_db(f.db,h,{'acoustic':{'identity':updated[0],'payload':json.loads(updated[1])}},f.profile,1.)
        with self.assertRaises(ValueError):f.track()
        with self.assertRaises(ValueError):replay.snapshot(f.db,f.k,f.profile,h,ci)
    def test_all_explicit_targets_preflight(self):
        f=self.f;count=0
        for language in ('my','zh','en','ja'):
            profile=lp.load(pathlib.Path('profiles')/(language+'.json'))
            for kind,choices in lp.ANALYSIS_TARGETS.items():
                for j,target in enumerate(choices):
                    for mode,backends in [('cpu',[]),('gpu',[]),('gpu',['omni']),('gpu',['whisper','omni'])]:
                        p=profile|{'analysis_targets':{kind:target}}
                        expected='NEED_UNSUPPORTED_TARGET' if j else 'TARGET_RESOURCE_UNAVAILABLE' if (kind=='vocal_pitch' and mode=='cpu' or kind in ('asr','association') and not backends) else 'READY'
                        self.assertEqual(request_plan.plan(f.k,p,mode,backends)[kind]['status'],expected);count+=1
        self.assertEqual(count,160)
        f.x.profile=f.profile|{'analysis_targets':{'asr':'word_alignment','vocal_pitch':'verified_voicing','association':'syllable_alignment'}}
        with self.assertRaises(request_plan.TargetFailure) as e:f.track()
        self.assertEqual(set(e.exception.details),{'asr','vocal_pitch','association'})
        self.assertEqual(f.calls,[]);self.assertEqual(f.db.execute('SELECT count(*) FROM source').fetchone()[0],0)
        f.x.profile=f.profile|{'analysis_targets':{'asr':'text_candidate'}}
        with self.assertRaisesRegex(ValueError,'TARGET_RESOURCE_UNAVAILABLE'):f.track()
    def test_explicit_supported_target_bound_to_context(self):
        f=self.f;f.x.profile=f.profile=f.profile|{'analysis_targets':{'production':'level_proxies','harmony_structure':'triad_candidate'}}
        f.payload['harmony_structure']['chord_windows'][0].update(label='C:maj',similarity=.9,margin=.1)
        h,ci,pid=self.complete()
        b,ctx,_=replay.snapshot(f.db,f.k,f.profile,h,ci)
        self.assertEqual(set(ctx['requested_targets']),{'production','harmony_structure'})
        self.assertTrue(all(x['status']=='CANDIDATE_AVAILABLE_NOT_VERIFIED' for x in ctx['requested_targets'].values()))
        self.assertEqual(replay.assess(f.db,f.k,f.profile,h,ci,replay.digest(b))['review']['requested_targets'],ctx['requested_targets'])
        self.assertTrue(unified.verify_completion(f.db,'s',pid,f.k,f.profile,'cpu',[],f.cfg))
    def test_explicit_empty_candidate_blocks_completion(self):
        f=self.f;f.x.profile=f.profile|{'analysis_targets':{'harmony_structure':'triad_candidate'}}
        with self.assertRaises(request_plan.TargetFailure) as e:f.track()
        self.assertEqual(e.exception.code,'EXPLICIT_TARGET_INCOMPLETE')
        self.assertEqual(e.exception.details['harmony_structure']['status'],'TARGET_INCOMPLETE_NO_CANDIDATE')
        self.assertIsNone(f.x.last_context_identity)
        self.assertIsNone(f.db.execute("SELECT 1 FROM stage WHERE name='knowledge_context'").fetchone())
    def test_goal_binding_strict_context_and_values(self):
        f=self.f;c=f.k['claims']['K10-CL-EV12@1']
        found=available(fixtures.Runtime().obs(),'a'*64,profile=f.profile)
        def check(data,mode='gpu',backends=('omni',),language='en'):
            return targets.evaluate(c,'COLLECT_CANDIDATE',data,language,'INSUFFICIENT_EVIDENCE',mode,list(backends))['route']
        self.assertEqual(check(found),'CANDIDATE_AVAILABLE_NOT_VERIFIED')
        for mode,b in [('cpu',()),('gpu',()),('gpu',('whisper',))]:
            self.assertEqual(check(found,mode,b),'INVALID_CANDIDATE_BINDING')
        self.assertEqual(check(found,language='zh'),'INVALID_CANDIDATE_BINDING')
        for change in ({'unexpected':1},{'count':True},{'count':0},{'time_kind':'FAKE_WORD_ALIGNMENT'}):
            bad=copy.deepcopy(found);bad['transcript'][0]['facts'].update(change)
            self.assertEqual(check(bad),'INVALID_CANDIDATE_BINDING')
        bad=copy.deepcopy(found);bad['transcript'].append(copy.deepcopy(bad['transcript'][0]))
        self.assertEqual(check(bad),'INVALID_CANDIDATE_BINDING')
        bad=copy.deepcopy(found);bad['transcript'].append({'stage':'asr_whisper','identity':'b'*64,'facts':{'count':1,'time_kind':'decoder_segment_candidate','language':'en'}})
        self.assertEqual(check(bad),'INVALID_CANDIDATE_BINDING')
        self.assertEqual(check(bad,backends=('omni','whisper')),'CANDIDATE_AVAILABLE_NOT_VERIFIED')
    def test_explicit_gpu_mock_actual_targets(self):
        f=self.f;f.x.mode='gpu';f.x.asr=['omni'];f.x.gpu_root=f.root;f.x.omni_root=f.root
        f.x.profile=f.profile=f.profile|{'analysis_targets':{'vocal_pitch':'pitch_candidate','asr':'text_candidate','association':'chunk_association'}}
        f.cfg['models']={'demucs_whisper_receipt':'d','omni_receipt':'o'}
        f.features.arrangement=lambda p:f.payload['arrangement']
        f.features.pitch=lambda p:f.payload['vocal_pitch']
        f.features.link_text_pitch=lambda *a,**k:{'status':'CHUNK_ASSOCIATION_ONLY','segments':[{'start_s':0.,'end_s':1.,'text_codepoint_count':4,'language_declared':'en','pitch_samples':1,'median_hz':440.,'span_semitones':0.}],'syllable_alignment':None}
        def worker(py,action,modelroot,src,dst,runroot,day,profile):
            if action=='separate':
                d=dst/'955717e8'/'track';d.mkdir(parents=True)
                for stem in ('vocals','bass','drums','other'):(d/(stem+'.wav')).write_bytes(stem.encode())
            else:dst.write_text(json.dumps(f.payload['asr_omni']))
        with patch('unified.worker',side_effect=worker),patch('unified.transcode'):
            h=f.track()
        b,ctx,_=replay.snapshot(f.db,f.k,f.profile,h,f.x.last_context_identity)
        self.assertEqual(set(ctx['requested_targets']),{'vocal_pitch','asr','association'})
        self.assertTrue(all(x['status']=='CANDIDATE_AVAILABLE_NOT_VERIFIED' for x in ctx['requested_targets'].values()))
        self.assertEqual(replay.assess(f.db,f.k,f.profile,h,f.x.last_context_identity,replay.digest(b))['acceptedClaims'],0)
if __name__=='__main__':unittest.main()
