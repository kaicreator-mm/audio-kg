"""Focused adaptive R policy and current grant tests; no real dispatch."""
import copy,json,os,pathlib,tempfile,time,unittest
import numpy as np
from scipy.io import wavfile
from song_assets import r48_stereo_candidate as m
from song_assets.r48_protection import seal
class TestAdaptive(unittest.TestCase):
    def setUp(self):
        self.a=json.loads(pathlib.Path(os.environ['R48_TEST_LEDGER']).read_text())
        b=self.a['g_first_b01_observations']['rows'][4];c=self.a['g_first_b02_protection']['rows'][4]
        e=self.a['r48_selected_batch_policy']['grants']['R48-DEV-05-E']['outcome']
        self.r=dict(scope=m.SCOPE,source=b['source'],technical_clock=b['technical_clock'],route=m.ROUTE,arm='R',gain_db=m.adaptive_gain(e['input_peak']),ceiling_db=-1,map_sha256=c['map_sha256'],b01_pin=b['protection_sha256'],b02_pin=c['b02_pin'],budget={'candidates':1,'max_seconds':120,'gpu_bytes':0},runtime=m.runtime(),authority={'family':'R48-DEV-05','claim':'R48-G2-C02-572-01','run_id':'1'*64,'controller_ref':'2'*40},rollback='ORIGINAL_IMMUTABLE')
        self.pin=m.sha(m.canon(self.r));self.pins=m.code_pins();self.dest='/private/test-only/no-output'
        self.snap={'ledger':self.a,'native_ready':True,'task':572,'version':'3'*40,'control':'4'*40}
        self.a['r48_selected_batch_policy']['grants']['R48-DEV-05-R']=dict(state='IN_FLIGHT',remaining_candidates=1,expires_unix=time.time()+300,recipe_sha256=self.pin,destination=self.dest,claim=self.r['authority']['claim'],run_id='1'*64,authorization_base_ref='2'*40,version_head='3'*40,code_pins=self.pins,runtime_sha256=m.sha(m.canon(self.r['runtime'])))
    def ok(self,s=None,r=None,p=None,phase='BEFORE_STAGE'):
        return m.verify(self.snap if s is None else s,self.r if r is None else r,self.pin if p is None else p,self.dest,phase,time.time(),self.pins)
    def test_policy(self):
        self.assertEqual(m.adaptive_gain(-1.1),0.)
        self.assertAlmostEqual(m.adaptive_gain(.2),-1.4)
        self.assertAlmostEqual(m.adaptive_gain(1.638788086092077),-2.838788086092077)
        for x in (2,float('nan'),True,None):
            with self.assertRaises(ValueError):m.adaptive_gain(x)
    def test_current_binding(self):
        for phase in ('BEFORE_STAGE','BEFORE_COMMIT','PUBLISH_MARKER'):self.assertTrue(self.ok(phase=phase))
        for path,value in [(('generation',),1),(('r48_selected_batch_policy','grants','R48-DEV-05-R','state'),'CONSUMED'),(('r48_selected_batch_policy','grants','R48-DEV-05-E','state'),'IN_FLIGHT'),(('r48_selected_batch_policy','grants','R48-DEV-05-E','outcome','input_peak'),.1),(('g_first_c01_baseline','results',4,'outcome','pcm_sha256'),'0'*64),(('concurrency','pending_claims'),[])]:
            s=copy.deepcopy(self.snap);v=s['ledger']
            for k in path[:-1]:v=v[k]
            v[path[-1]]=value
            self.assertFalse(self.ok(s=s),str(path))
        s=copy.deepcopy(self.snap);s['task']=571;self.assertFalse(self.ok(s=s))
        r=copy.deepcopy(self.r);r['gain_db']=-3;self.assertFalse(self.ok(r=r,p=m.sha(m.canon(r))))
    def test_numeric_worker(self):
        from music_algorithms.r46_mix_headroom import measure
        with tempfile.TemporaryDirectory() as td:
            d=pathlib.Path(td);n=44100;t=np.arange(n)/44100
            x=np.column_stack([1.06*np.sin(2*np.pi*440*t),.9*np.sin(2*np.pi*613*t)]).astype('<f4')
            wavfile.write(d/'source.audio',44100,x);raw=(d/'source.audio').read_bytes()
            ss=dict(role='G',source_sha256=m.sha(raw),pcm_sha256=m.sha(x.tobytes()),stream='a:0',rate=44100,channels=2,frames=n);ss['clock_id']=seal(ss)
            r=copy.deepcopy(self.r);r['source']=ss;r['gain_db']=m.adaptive_gain(measure(x,44100)['conservative_peak_db'])
            r['technical_clock']=m.sha(m.canon(dict(source_sha256=ss['source_sha256'],pcm_sha256=ss['pcm_sha256'],stream='a:0',rate=44100,channels=2,frames=n,decoder=r['runtime']['decoder'],format='f32le',no_resampling=True)))
            (d/'recipe.json').write_bytes(m.canon(r));q=m._worker(d)
            self.assertEqual(q['state'],'STAGED');self.assertEqual(q['arm'],'R');self.assertLessEqual(q['output_peak'],-1);self.assertTrue(q['common_scalar_invariant']);self.assertFalse((d/'COMMITTED.json').exists())
            r['gain_db']=-3;(d/'recipe.json').write_bytes(m.canon(r))
            with self.assertRaisesRegex(ValueError,'ADAPTIVE_GAIN_DRIFT'):m._worker(d)
if __name__=='__main__':unittest.main()
