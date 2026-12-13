import json,pathlib,subprocess,sys,tempfile,unittest
from unittest.mock import patch
import numpy as np
from scipy.io import wavfile
from .test_r46_recipe_runner import fixture
from .r46_recipe_runner import sha,seal,invoke_generated
from .r46_private_output import persist_generated

class OutputTests(unittest.TestCase):
    def test_actual_cli_output(self):
        raw,r=fixture()
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);s=p/'source.f32';s.write_bytes(raw);j=p/'recipe.json';j.write_text(json.dumps(r))
            g=p/'grant.json';g.write_text(json.dumps(dict(scope='OPERATOR_GENERATED_FIXTURE_ONLY',recipe_sha256=seal(r),route=r['route'])))
            dest=p/'out'
            cmd=[sys.executable,'-m','song_assets.r46_recipe_runner','generated','--recipe',str(j),'--recipe-sha256',seal(r),'--source',str(s),'--grant',str(g),'--output-dir',str(dest)]
            out=subprocess.run(cmd,capture_output=True,text=True,timeout=30);q=json.loads(out.stdout)
            self.assertEqual(out.returncode,0,q);self.assertEqual(q['state'],'COMMITTED_GENERATED_PRIVATE')
            rec=json.loads((dest/'COMMITTED.json').read_text());rate,y=wavfile.read(dest/'candidate.wav')
            self.assertEqual(rate,48000);self.assertEqual(len(y),48000);self.assertEqual(sha(y.tobytes()),rec['output_pcm_sha256']);self.assertEqual(sha((dest/'candidate.wav').read_bytes()),rec['wav_sha256'])
            self.assertEqual(s.read_bytes(),raw);self.assertEqual(y[:4800].tobytes(),raw[:4800*4]);self.assertEqual(y[43200:].tobytes(),raw[43200*4:])
            print('candidate',rec['wav_sha256'],rec['output_pcm_sha256'],(dest/'candidate.wav').stat().st_size)
    def test_actual_native_cli_plan(self):
        from .test_r46_drive_preflight import PreflightTests
        from .r46_drive_preflight import canonical
        PreflightTests.setUpClass()
        try:
            rr=PreflightTests.r;source=PreflightTests.p
            raw,r=fixture();n=rr['frames']
            r.update(scope='PRIVATE_REAL_SOURCE_READ_ONLY',editable=[],protected=[[0,n]],control=rr['pcm_sha256'])
            r['source']=dict(sha256=rr['source_sha256'],pcm_sha256=rr['pcm_sha256'],clock_id=rr['clock_id'],rate=rr['rate'],channels=rr['channels'],frames=n,role=rr['role'],rights=rr['rights'])
            with tempfile.TemporaryDirectory() as d:
                p=pathlib.Path(d);j=p/'recipe.json';j.write_text(json.dumps(r));receipt=p/'native.json';receipt.write_text(json.dumps(rr))
                cmd=[sys.executable,'-m','song_assets.r46_recipe_runner','plan','--recipe',str(j),'--recipe-sha256',seal(r),'--source',str(source),'--native-receipt',str(receipt),'--native-receipt-sha256',sha(canonical(rr))]
                out=subprocess.run(cmd,capture_output=True,text=True,timeout=30);q=json.loads(out.stdout)
                self.assertEqual(out.returncode,2,q);self.assertEqual(q['reason'],'REAL_ROUTE_NOT_ADMITTED');self.assertTrue(q['pcm_verified']);self.assertTrue(q['clock_verified'])
                self.assertEqual(sha(source.read_bytes()),rr['source_sha256'])
        finally:PreflightTests.tearDownClass()
    def direct(self,dest,authorize=lambda *a:True,**kw):
        raw,r=fixture();y=np.frombuffer(raw,dtype='<f4').copy();y[4800:43200]*=.9
        args=dict(raw=raw,recipe=r,recipe_sha256=seal(r),output_sha256=sha(y.tobytes()),authorize=authorize);args.update(kw)
        return persist_generated(dest,y,**args)
    def test_collision(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'out';p.mkdir();(p/'existing').write_text('untouched')
            with self.assertRaisesRegex(ValueError,'OUTPUT_EXISTS'):self.direct(p)
            self.assertEqual((p/'existing').read_text(),'untouched')
    def test_revocation(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'out';calls=iter([True,False])
            with self.assertRaisesRegex(ValueError,'OUTPUT_GRANT_REVOKED'):self.direct(p,lambda *a:next(calls))
            self.assertFalse(p.exists())
            self.direct(p);self.assertTrue((p/'COMMITTED.json').exists());self.assertFalse((p/'.receipt.pending').exists())
    def test_disk_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'out'
            with patch('song_assets.r46_private_output.wavfile.write',side_effect=OSError('injected')):
                with self.assertRaises(OSError):self.direct(p)
            self.assertFalse(p.exists())
    def test_bad_pcm_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'out'
            with self.assertRaisesRegex(ValueError,'OUTPUT_PCM_PIN'):self.direct(p,output_sha256='0'*64)
            self.assertFalse(p.exists())
    def test_real_refuses_output(self):
        raw,r=fixture();r['scope']='PRIVATE_REAL_SOURCE_READ_ONLY';r['source']['rights']='PRIVATE_OBSERVATION_ONLY';r['editable']=[];r['protected']=[[0,48000]]
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'out';q=invoke_generated(r,raw,seal(r),lambda *a:True,p)
            self.assertEqual(q['reason'],'REAL_ROUTE_NOT_ADMITTED');self.assertFalse(p.exists())
if __name__=='__main__':unittest.main()
