import json,pathlib,tempfile,unittest
import numpy as np
from scipy.io import wavfile
from .r46_stereo_candidate import sha,canon,runtime,execute_candidate,BASE,ROUTE
from music_algorithms.r46_mix_headroom import propose

class StereoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.p=pathlib.Path(cls.tmp.name);cls.source=cls.p/'fixture.wav'
        t=np.arange(44100)/44100;z=1.1*np.sin(2*np.pi*997*t)
        cls.x=np.column_stack((z,.61*z)).astype('<f4');wavfile.write(cls.source,44100,cls.x)
        h=sha(cls.source.read_bytes());ph=sha(cls.x.tobytes());rt=runtime()
        c=sha(canon(dict(source_sha256=h,pcm_sha256=ph,rate=44100,channels=2,frames=44100,decoder=rt['decoder'],format='f32le',no_resampling=True)))
        p=propose(cls.x,rate=44100,clock_id=c,expected_pcm_sha256=ph,read_only=True)
        cls.r=dict(scope='GENERATED_STEREO_FIXTURE',base=BASE,source=dict(id='GENERATED_STEREO_FIXTURE',sha256=h,pcm_sha256=ph,clock_id=c,rate=44100,channels=2,frames=44100,role='target',rights='OPERATOR_GENERATED_FIXTURE_ONLY'),route=ROUTE,intent='HEADROOM_ONLY',gain_db=p['gain_db'],ceiling_db=-1,max_cut_db=3,editable=[[0,44100]],protected=[],original_protected=[[0,44100]],control=ph,rollback='ORIGINAL_IMMUTABLE',budget=dict(candidates=1,max_seconds=30),runtime=rt,authority={'scope':'GENERATED_FIXTURE_TEST'})
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def call(self,name,**kw):
        r=kw.pop('recipe',json.loads(canon(self.r)));args=dict(authorize=lambda *a:True);args.update(kw)
        return execute_candidate(self.source,r,sha(canon(r)),self.p/name,**args)
    def test_actual_stereo(self):
        q=self.call('actual');self.assertEqual(q['state'],'COMMITTED_PRIVATE_CANDIDATE',q)
        p=self.p/'actual';rate,z=wavfile.read(p/'candidate.wav')
        self.assertEqual((rate,z.shape),(44100,(44100,2)));self.assertEqual(sha(z.tobytes()),q['output_pcm_sha256'])
        self.assertEqual(sha((p/'candidate.wav').read_bytes()),q['wav_sha256']);self.assertEqual(json.loads((p/'COMMITTED.json').read_text()),q)
        self.assertEqual(sha(self.source.read_bytes()),self.r['source']['sha256']);self.assertLessEqual(q['output_peak'],-1)
        self.assertLessEqual(q['matched_control_max_residual'],2e-7)
        print('stereo',q['gain_db'],q['input_peak'],q['output_peak'],q['input_lufs'],q['output_lufs'],q['matched_control_max_residual'],q['wav_sha256'])
    def test_no_grant(self):
        q=self.call('denied',authorize=lambda *a:False);self.assertEqual(q['reason'],'EXTERNAL_GRANT');self.assertFalse((self.p/'denied').exists())
    def test_revoke(self):
        q=self.call('revoked',authorize=lambda pin,r,phase:phase!='PUBLISH_MARKER')
        self.assertEqual(q['reason'],'EXTERNAL_GRANT');self.assertFalse((self.p/'revoked').exists())
    def test_actual_cancel(self):
        calls=[0]
        def cancel():calls[0]+=1;return calls[0]>=2
        q=self.call('cancel',cancel=cancel)
        self.assertEqual(q['reason'],'CANCELLED');self.assertFalse((self.p/'cancel').exists());self.assertEqual(list(self.p.glob('.akg-stage-*')),[])
    def test_actual_deadline(self):
        r=json.loads(canon(self.r));r['budget']['max_seconds']=1
        q=self.call('deadline',recipe=r)
        self.assertEqual(q['reason'],'TIME_BUDGET',q)
        self.assertFalse((self.p/'deadline').exists());self.assertEqual(list(self.p.glob('.akg-stage-*')),[])
    def test_collision(self):
        p=self.p/'existing';p.mkdir();(p/'sentinel').write_text('keep')
        q=self.call('existing');self.assertEqual(q['reason'],'OUTPUT_EXISTS_OR_PARENT');self.assertEqual((p/'sentinel').read_text(),'keep')
    def test_gain_mismatch(self):
        r=json.loads(canon(self.r));r['gain_db']=-1.5
        q=self.call('gain',recipe=r);self.assertIn('SEALED_GAIN_MISMATCH',q['reason']);self.assertFalse((self.p/'gain').exists())
    def test_real_manifest_missing(self):
        r=json.loads(canon(self.r));r['scope']='PRIVATE_RESEARCH_DERIVATIVE'
        self.assertEqual(self.call('real',recipe=r)['reason'],'MANIFEST_PIN')
    def test_protection(self):
        r=json.loads(canon(self.r));r['protected']=[[1,2]]
        self.assertEqual(self.call('protection',recipe=r)['reason'],'SUPPORT')
    def test_clock_mismatch(self):
        r=json.loads(canon(self.r));r['source']['clock_id']='0'*64
        self.assertIn('CLOCK_PIN',self.call('clock',recipe=r)['reason'])
if __name__=='__main__':unittest.main()
