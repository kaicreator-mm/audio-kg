"""Synthetic staged-transaction tests; no actual grants or real song editing."""
import pathlib
import shutil
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from scipy.io import wavfile
from music_algorithms.r49_native_peak import render_fixture,map_pin,pcm_pin
from music_algorithms.test_r49_native_peak import fixture
from . import r49_staged_candidate as c


class Staged(unittest.TestCase):
    def setup_stage(self,root,arm='R',run_id='a'*64):
        x=fixture(44100);n=len(x);p=pcm_pin(x)
        stage=root/'.r49-stage-fixture';stage.mkdir(mode=0o700);source=stage/'source.audio';wavfile.write(source,44100,x)
        src=dict(role='G',source_sha256=c.sha(source.read_bytes()),pcm_sha256=p,stream='a:0',rate=44100,channels=2,frames=n);src['clock_id']=c.seal(src)
        y,q=render_fixture(x,44100,p,[[0,n]],map_pin(44100,n,p,[[0,n]]),synthetic_fixture=True)
        self.assertEqual(q['state'],'RENDERED_FIXTURE')
        r=dict(source=src,arm=arm,footprint=q['footprint'] if arm=='R' else [[0,n]],map=dict(editable=[[0,n]]),ceiling_db=-1,max_cut_db=3,gain_db=-3,run_id=run_id,destination=str(root/'out'))
        pin=c.seal(r);c.write_exclusive(stage/'recipe.json',c.canonical(r));c.write_exclusive(root/('.r49-attempt-'+r['run_id']),c.run_record(stage,r))
        return stage,r,x,y

    def test_live_denial_before_paths(self):
        r={};pin=c.seal(r)
        with patch.object(c,'live_preflight',return_value={'state':'HOLD','reason':'NO_CURRENT_GRANTS'}):
            q=c.execute_candidate('/nonexistent/never-opened',r,pin)
        self.assertEqual(q['reason'],'LIVE:NO_CURRENT_GRANTS')

    def test_actual_decode_and_staged_roundtrip(self):
        runtime=c.runtime_descriptor();self.assertTrue(runtime['tools']['ffmpeg']['sha256'])
        for arm in ('E','R'):
            with tempfile.TemporaryDirectory() as td:
                root=pathlib.Path(td);stage,r,x,y=self.setup_stage(root,arm);raw=(stage/'source.audio').read_bytes()
                with patch.object(c,'live'),patch.object(c,'require_runtime',return_value=runtime):
                    q=c.stage_worker(stage)
                    with self.assertRaises(FileExistsError):c.stage_worker(stage)
                self.assertEqual(q['state'],'STAGED');self.assertEqual(q['source']['pcm_sha256'],pcm_pin(x))
                self.assertLessEqual(q['ebu_dbtp'],-1.1)
                rate,z=wavfile.read(stage/'candidate.wav');self.assertEqual(rate,44100)
                expected=y if arm=='R' else (x.astype(float)*10**(-3/20)).astype('<f4')
                self.assertEqual(z.tobytes(),expected.tobytes());self.assertEqual((stage/'source.audio').read_bytes(),raw)
                dest=pathlib.Path(r['destination']);checks=[]
                result=c.publish(stage,dest,r,q,lambda:checks.append(1));self.assertEqual(len(checks),2)
                self.assertEqual(result['state'],'COMMITTED_PRIVATE_CANDIDATE');self.assertTrue((dest/'COMMITTED.json').is_file());self.assertEqual((dest/'candidate.wav').stat().st_mode&0o777,0o600)
                c.readback(dest/'candidate.wav',q,r);print('fixture',arm,'grid',q['grid_db'],'ebu',q['ebu_dbtp'],flush=True)

    def test_footprint_and_raw_pin(self):
        with tempfile.TemporaryDirectory() as td:
            stage,r,x,_=self.setup_stage(pathlib.Path(td));r['footprint']=[]
            with self.assertRaisesRegex(ValueError,'FOOTPRINT_DRIFT_OR_PROTECTED'):c.render_pcm(x,r)
            r['source']['source_sha256']='b'*64
            with self.assertRaisesRegex(ValueError,'RAW_SOURCE_PIN'):c.decode(stage/'source.audio',r,c.runtime_descriptor())

    def test_publish_rollback_and_exclusive_lock(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);stage,r,_,_=self.setup_stage(root)
            with self.assertRaises(FileExistsError):c.write_exclusive(root/('.r49-attempt-'+r['run_id']),b'overwrite')
            with patch.object(c,'live'),patch.object(c,'require_runtime',return_value=c.runtime_descriptor()):q=c.stage_worker(stage)
            dest=pathlib.Path(r['destination']);checks=[]
            def revoked():
                checks.append(1)
                if len(checks)==2:raise ValueError('REVOKED')
            with self.assertRaisesRegex(ValueError,'REVOKED'):c.publish(stage,dest,r,q,revoked)
            self.assertFalse(dest.exists());self.assertTrue((root/('.r49-attempt-'+r['run_id'])).exists())

    def test_durable_worker_uniqueness(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);stage,r,_,_=self.setup_stage(root)
            alternate=root/'.r49-stage-other';shutil.copytree(stage,alternate)
            marker=root/('.r49-worker-attempt-'+r['run_id'])
            runtime=c.runtime_descriptor()
            with patch.object(c,'live'),patch.object(c,'require_runtime',return_value=runtime):
                with self.assertRaisesRegex(ValueError,'ATTEMPT_STAGE_BINDING'):c.stage_worker(alternate)
                self.assertFalse(marker.exists())
                self.assertEqual(c.stage_worker(stage)['state'],'STAGED')
                self.assertEqual(marker.read_bytes(),c.run_record(stage,r))
                with self.assertRaises(FileExistsError):c.stage_worker(stage)
                with self.assertRaisesRegex(ValueError,'ATTEMPT_STAGE_BINDING'):c.stage_worker(alternate)
                shutil.rmtree(stage);shutil.copytree(alternate,stage)
                self.assertTrue(marker.exists())
                with self.assertRaises((FileExistsError,ValueError)):c.stage_worker(stage)
                shutil.rmtree(stage)
                other,r2,_,_=self.setup_stage(root,run_id='b'*64)
                self.assertEqual(c.stage_worker(other)['state'],'STAGED')
                self.assertTrue((root/('.r49-worker-attempt-'+r2['run_id'])).exists())

    def test_readback_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);stage,r,_,_=self.setup_stage(root)
            with patch.object(c,'live'),patch.object(c,'require_runtime',return_value=c.runtime_descriptor()):q=c.stage_worker(stage)
            dest=pathlib.Path(r['destination']);dest.mkdir();(dest/'keep').write_bytes(b'keep')
            with self.assertRaises(FileExistsError):c.publish(stage,dest,r,q,lambda:None)
            self.assertEqual((dest/'keep').read_bytes(),b'keep')
            with (stage/'candidate.wav').open('ab') as f:f.write(b'x')
            with self.assertRaisesRegex(ValueError,'WAV_READBACK'):c.publish(stage,root/'other',r,q,lambda:None)
            self.assertFalse((root/'other').exists())

if __name__=='__main__':unittest.main()
