import json,sqlite3,unittest,tempfile,math,pathlib,types
from unittest.mock import patch
import numpy as np
import soundfile as sf
import acoustic,features,unified,aggregate,evaluate
P=pathlib.Path
class TestPipeline(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=P(self.t.name);self.db=unified.open_db(self.root/'test.db')
    def tearDown(self):self.db.close();self.t.cleanup()
    def wav(self,name,y):
        p=self.root/(name+'.wav');sf.write(p,y,22050);return p
    def manifest(self):
        p='album/track.mp3';size=300;mtime='2026-01-01';s=acoustic.stable_hash(unified.REMOTE+'\0'+p+'\0'+str(size)+'\0'+mtime);return {'profile':'music-acoustic-v2','remote':unified.REMOTE,'audio':[{'id':s,'path':p,'size':size,'mtime':mtime}]}
    def test_manifest(self):self.assertEqual(len(unified.validated_manifest(self.manifest())),1)
    def test_manifest_drift(self):
        m=self.manifest();m['audio'][0]['size']+=1
        with self.assertRaises(ValueError):unified.validated_manifest(m)
    def test_path_traversal(self):
        m=self.manifest();m['audio'][0]['path']='../track.mp3'
        with self.assertRaises(ValueError):unified.validated_manifest(m)
    def test_cache_and_invalidation(self):
        c=[]
        def fn():c.append(1);return {'x':1}
        for i in [1,1,2]:unified.stage(self.db,'s','h','a',{'v':i},fn)
        self.assertEqual(len(c),2);self.assertEqual(self.db.execute('SELECT count(*) FROM stage').fetchone()[0],2)
    def test_failed_stage_retry(self):
        def fail():raise ValueError()
        with self.assertRaises(ValueError):unified.stage(self.db,'s','h','a',{},fail)
        self.assertEqual(self.db.execute('SELECT count(*) FROM stage').fetchone()[0],0)
        self.assertEqual(unified.stage(self.db,'s','h','a',{},lambda:{'ok':1})[0],{'ok':1})
    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError):unified.stage(self.db,'s','h','a',{},lambda:{'bad':float('nan')})
    def test_silence(self):self.assertEqual(features.harmonic_structure(self.wav('silent',np.zeros(22050*2)))['status'],'NEAR_SILENCE')
    def test_chords(self):
        t=np.arange(22050*5)/22050;y=sum(.12*np.sin(2*np.pi*f*t) for f in (261.626,329.628,391.995));r=features.harmonic_structure(self.wav('chord',y));self.assertEqual(len(r['vector']),40);self.assertEqual(r['chord_windows'][0]['label'],'C:maj')
    def test_pitch_and_association(self):
        t=np.arange(22050*2)/22050;p=features.pitch(self.wav('tone',.3*np.sin(2*np.pi*440*t)));self.assertLess(abs(p['windows'][0]['median_hz']-440),5);self.assertEqual(p['note_candidates'][0]['midi'],69)
        a=features.link_text_pitch({'segments':[{'start':0,'end':1,'text':'မြန်မာ'}]},p);self.assertIsNone(a['syllable_alignment']);self.assertGreater(a['segments'][0]['pitch_samples'],0)
    def test_stem_activity(self):
        p=self.wav('stem',np.ones(22050)*.2);r=features.arrangement({'vocals':p});self.assertAlmostEqual(r['stems']['vocals']['rms'],.2,places=3)
    def test_transcript(self):
        x={'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','model':'omniASR_CTC_1B_v2','language':'UNCONDITIONED','target_language':'mya_Mymr','time_kind':'input_chunk_only','segments':[{'start':0,'end':1,'text':'မြန်မာ'}]};self.assertEqual(unified.transcript(x,2,x['model']),x);x['segments'][0]['end']=100
        with self.assertRaises(ValueError):unified.transcript(x,2,x['model'])
    def test_aggregate_selected_identity(self):
        for i in range(3):unified.stage(self.db,str(i),str(i),'harmony_structure',{'v':1},lambda i=i:{'vector':[float(i)]*40,'chord_windows':[{'label':'C:maj'}]})
        r=aggregate.summarize(self.db,unified.identity('harmony_structure',{'v':1}),2);self.assertEqual(r['unique_content_rows'],3);self.assertEqual(sum(c['tracks'] for c in r['cluster_sizes']),3)
    def test_guard_gpu_busy(self):
        with patch('unified.shutil.disk_usage',return_value=types.SimpleNamespace(free=20*1024**3)),patch('acoustic.gpu_idle',return_value=False):
            with self.assertRaisesRegex(RuntimeError,'GPU_BUSY'):unified.guard(self.root,None,True)
    def test_guard_disk(self):
        with patch('unified.shutil.disk_usage',return_value=types.SimpleNamespace(free=1)):
            with self.assertRaisesRegex(RuntimeError,'DISK_GUARD'):unified.guard(self.root,None,False)
    def test_cpu_track_integration(self):
        t=np.arange(22050*3)/22050;p=self.wav('song',.2*np.sin(2*np.pi*440*t));x=types.SimpleNamespace(mode='cpu',root=self.root,date=None);cfg={'cpu_packages':{'numpy':'test'},'ffmpeg':'fixture'}
        with patch('unified.guard'):
            h=unified.track(self.db,'source',p,self.root,x,cfg)
        self.assertEqual(h,acoustic.digest(p));self.assertEqual(self.db.execute('SELECT count(*) FROM stage').fetchone()[0],3)
    def test_score_unicode_and_empty(self):
        self.assertEqual(evaluate.score('မြန်မာ၊','မြန်မာ')['cer'],0)
        self.assertIsNone(evaluate.score('','x')['cer'])
    def test_evaluate_pairing(self):
        h='a'*64;hh='b'*64
        for stage in ('asr_omni','asr_whisper'):
            unified.stage(self.db,'s',h,stage,{},lambda:{'segments':[{'text':'မြန်မာ'}]})
        unified.stage(self.db,'s2',hh,'asr_omni',{},lambda:{'segments':[{'text':'မြန်မာ'}]})
        refs=[{'content_sha':i,'reference_text':'မြန်မာ','verification':'HUMAN_VERIFIED'} for i in (h,hh)]
        r=evaluate.evaluate(self.db,refs,{n:{i:unified.identity(n,{}) for i in (h,hh)} for n in ('asr_omni','asr_whisper')});self.assertEqual(r['paired_tracks'],1);self.assertEqual(r['missing_paired_tracks'],1);self.assertEqual(r['scores']['asr_omni']['micro_cer'],0)
    def test_mock_gpu_track_integration(self):
        t=np.arange(22050*3)/22050;p=self.wav('song',.2*np.sin(2*np.pi*440*t));work=self.root/'work';work.mkdir();x=types.SimpleNamespace(mode='gpu',root=self.root,date='mock',gpu_root=self.root,omni_root=self.root,asr=['omni','whisper']);cfg={'cpu_packages':{'numpy':'test'},'ffmpeg':'fixture','models':{'demucs_whisper_receipt':'a','omni_receipt':'b'}}
        calls=[]
        def worker(py,action,root,src,dst,runroot,day,profile):
            calls.append(action)
            if action=='separate':
                out=dst/'955717e8'/'track';out.mkdir(parents=True)
                for name in ('vocals','bass','drums','other'):
                    sf.write(out/(name+'.wav'),.1*np.sin(2*np.pi*440*t),22050)
            else:
                seg={'start':0.,'end':2.,'text':'မြန်မာ'}
                if action=='whisper':seg.update(avg_logprob=-.2,no_speech_prob=.1,compression_ratio=1.)
                q={'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','model':'whisper-large-v3' if action=='whisper' else 'omniASR_CTC_1B_v2','language':'my' if action=='whisper' else 'UNCONDITIONED','time_kind':'decoder_segment_candidate' if action=='whisper' else 'input_chunk_only','segments':[seg]};q.update({'target_language':'mya_Mymr'} if action=='omni' else {});dst.write_text(json.dumps(q))
        with patch('unified.guard'),patch('unified.worker',side_effect=worker):unified.track(self.db,'source',p,work,x,cfg)
        self.assertEqual(calls,['separate','omni','whisper']);self.assertEqual(self.db.execute('SELECT count(*) FROM stage').fetchone()[0],10)
    def test_stereo_proxy(self):
        t=np.arange(22050*2)/22050;y=.1*np.sin(2*np.pi*440*t);r=features.production(self.wav('stereo',np.column_stack([y,y])));self.assertGreater(r['stereo']['correlation'],.999);self.assertAlmostEqual(r['stereo']['side_to_mid_energy'],0.)
    def test_smoke_gate(self):
        x=types.SimpleNamespace(root=self.root);pid='a'*64
        with self.assertRaisesRegex(RuntimeError,'GPU_SMOKE_REQUIRED'):unified.require_smoke(x,pid)
        unified.smoke_receipt_path(x,pid).write_text(json.dumps({'status':'GPU_SYNTHETIC_SMOKE_PASSED','plan_identity':pid}));unified.require_smoke(x,pid)
        with self.assertRaisesRegex(RuntimeError,'GPU_SMOKE_REQUIRED'):unified.require_smoke(x,'b'*64)
if __name__=='__main__':unittest.main()
