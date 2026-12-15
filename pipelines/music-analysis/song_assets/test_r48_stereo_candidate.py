"""G2 focused tests: real source metadata guards and generated numeric worker only."""
import copy, json, pathlib, tempfile, unittest, time, os
import numpy as np
from scipy.io import wavfile
from song_assets import r48_stereo_candidate as m
from song_assets.r48_protection import seal,reconcile

class TestG2(unittest.TestCase):
    def setUp(self):
        self.ledger=json.loads(pathlib.Path(os.environ['R48_TEST_LEDGER']).read_text())
        a=self.ledger; fam='R48-DEV-05'
        b=a['g_first_b01_observations']['rows'][4]
        c=a['g_first_b02_protection']['rows'][4]
        self.r=dict(scope=m.SCOPE,source=b['source'],technical_clock=b['technical_clock'],route=m.ROUTE,arm='E',gain_db=-3,ceiling_db=-1,map_sha256=c['map_sha256'],b01_pin=b['protection_sha256'],b02_pin=c['b02_pin'],budget={'candidates':1,'max_seconds':120,'gpu_bytes':0},runtime=m.runtime(),authority={'family':fam,'claim':'R48-G2-C01-571-01','run_id':'1'*64,'controller_ref':'2'*40},rollback='ORIGINAL_IMMUTABLE')
        self.pin=m.sha(m.canon(self.r));self.loaded=m.code_pins()
        self.dest='/private/test-only/no-output'
        self.snap={'ledger':a,'native_ready':True,'version':'3'*40,'control':'4'*40}
        a['r48_selected_batch_policy']['grants'][fam+'-E']=dict(state='IN_FLIGHT',remaining_candidates=1,expires_unix=time.time()+300,recipe_sha256=self.pin,destination=self.dest,claim=self.r['authority']['claim'],run_id='1'*64,authorization_base_ref='2'*40,version_head='3'*40,code_pins=self.loaded,runtime_sha256=m.sha(m.canon(self.r['runtime'])))
    def ok(self,s=None,r=None,p=None,d=None,phase='BEFORE_STAGE',now=None,loaded=None):
        return m.verify(self.snap if s is None else s,self.r if r is None else r,self.pin if p is None else p,self.dest if d is None else d,phase,time.time() if now is None else now,self.loaded if loaded is None else loaded)
    def test_metadata_only_three_phases(self):
        for phase in ('BEFORE_STAGE','BEFORE_COMMIT','PUBLISH_MARKER'):
            self.assertTrue(self.ok(phase=phase))
    def test_fail_closed(self):
        for path,value in [(('generation',),1),(('dispatch_enabled',),False),(('r48_selected_batch_policy','grants','R48-DEV-05-E','state'),'CONSUMED'),(('r48_selected_batch_policy','grants','R48-DEV-05-E','remaining_candidates'),0),(('r48_selected_batch_policy','grants','R48-DEV-05-E','run_id'),'a'*64),(('r48_selected_batch_policy','grants','R48-DEV-05-E','expires_unix'),0),(('r48_selected_batch_policy','grants','R48-DEV-05-E','version_head'),'a'*40)]:
            s=copy.deepcopy(self.snap);x=s['ledger']
            for k in path[:-1]:x=x[k]
            x[path[-1]]=value
            self.assertFalse(self.ok(s=s),str(path))
        self.assertFalse(self.ok(d='/different'))
        self.assertFalse(self.ok(p='0'*64))
        self.assertFalse(self.ok(phase='FAKE'))
        s=copy.deepcopy(self.snap);s['native_ready']=False;self.assertFalse(self.ok(s=s))
        s=copy.deepcopy(self.snap);s['ledger']['concurrency']['pending_claims']=[];self.assertFalse(self.ok(s=s))
        s=copy.deepcopy(self.snap);s['ledger']['g_first_b02_protection']['rows'][4]['protection_contribution']['unknown']=[];self.assertFalse(self.ok(s=s))
        pins=dict(self.loaded,route='a'*40);self.assertFalse(self.ok(loaded=pins))
    def test_generated_numeric_worker(self):
        # Worker test is staged ONLY; no current authority or publication.
        with tempfile.TemporaryDirectory() as td:
            d=pathlib.Path(td);n=44100
            t=np.arange(n)/44100
            x=np.column_stack([1.06*np.sin(2*np.pi*440*t),.9*np.sin(2*np.pi*613*t)]).astype('<f4')
            wavfile.write(d/'source.audio',44100,x)
            raw=(d/'source.audio').read_bytes()
            ss=dict(role='G',source_sha256=m.sha(raw),pcm_sha256=m.sha(x.tobytes()),stream='a:0',rate=44100,channels=2,frames=n)
            ss['clock_id']=seal(ss)
            r=copy.deepcopy(self.r);r['source']=ss
            r['technical_clock']=m.sha(m.canon(dict(source_sha256=ss['source_sha256'],pcm_sha256=ss['pcm_sha256'],stream='a:0',rate=44100,channels=2,frames=n,decoder=r['runtime']['decoder'],format='f32le',no_resampling=True)))
            (d/'recipe.json').write_bytes(m.canon(r))
            q=m._worker(d)
            self.assertEqual(q['state'],'STAGED')
            self.assertLessEqual(q['output_peak'],-1)
            self.assertTrue(q['common_scalar_invariant'])
            self.assertEqual(q['protected'],[[0,n]])
            self.assertFalse((d/'COMMITTED.json').exists())
            self.assertEqual(m.sha((d/'source.audio').read_bytes()),ss['source_sha256'])

if __name__=='__main__':unittest.main()
