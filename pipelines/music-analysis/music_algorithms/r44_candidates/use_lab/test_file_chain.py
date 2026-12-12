import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import soundfile as sf
import file_chain as m
import linked_block as l

class FileChainTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.d=Path(self.t.name);self.src=self.d/'in.wav';self.dst=self.d/'out.wav'
        self.fp=m.write_fixture(self.src,16385,2);self.h,self.s=m.settings()
    def tearDown(self):self.t.cleanup()
    def run_file(self,**kw):return m.render_generated(self.src,self.dst,self.fp,self.h,self.s,8192,**kw)
    def assert_clean(self):self.assertFalse(list(self.d.glob('.r44-stage-*')))
    def test_exact_stereo_tail(self):
        r=self.run_file();x=sf.read(self.src,dtype='float32')[0];y=sf.read(self.dst,dtype='float32')[0];ref,_=l.run(x,self.h,self.s,8192)
        np.testing.assert_array_equal(y,ref);self.assertEqual(r['completed_blocks'],3);self.assertEqual(m.scan(self.dst,8192)[0],r['output']);self.assert_clean()
    def test_mono(self):
        self.fp=m.write_fixture(self.src,16385,1);r=self.run_file();self.assertEqual(r['output']['shape'],[16385]);self.assertEqual(m.scan(self.dst,8192)[0],r['output'])
    def test_wrong_hash(self):
        self.fp['sha256']='f'*64;r=self.run_file();self.assertEqual(r['reason'],'INPUT_FINGERPRINT_MISMATCH');self.assertFalse(self.dst.exists());self.assert_clean()
    def test_cancel(self):
        r=self.run_file(cancel=lambda k:k>=1);self.assertEqual(r['reason'],'CANCELLED');self.assertEqual(r['completed_blocks'],1);self.assertFalse(self.dst.exists());self.assert_clean()
    def test_cancel_before_publish(self):
        r=self.run_file(cancel=lambda k:k>=3);self.assertEqual(r['reason'],'CANCELLED');self.assertEqual(r['completed_blocks'],3);self.assertFalse(self.dst.exists());self.assert_clean()
    def test_occupied(self):
        self.dst.write_bytes(b'preserve');with_raises=self.assertRaises(FileExistsError)
        with with_raises:self.run_file()
        self.assertEqual(self.dst.read_bytes(),b'preserve');self.assert_clean()
    def test_same_path(self):
        with self.assertRaises(FileExistsError):m.render_generated(self.src,self.src,self.fp,self.h,self.s)
        self.assertEqual(m.scan(self.src,8192)[0],self.fp)
    def test_late_range(self):
        self.fp=m.write_fixture(self.src,96000,2,late=True);self.h,self.s=m.settings(True);r=self.run_file();self.assertEqual(r['reason'],'STAGE_OUTPUT_RANGE');self.assertGreater(r['completed_blocks'],0);self.assertFalse(self.dst.exists());self.assert_clean()
    def test_input_range(self):
        x=sf.read(self.src,dtype='float32')[0];x[-1,1]=1.1;sf.write(self.src,x,48000,subtype='FLOAT');r=self.run_file();self.assertEqual(r['reason'],'INPUT_RANGE');self.assertFalse(self.dst.exists());self.assert_clean()
    def test_header(self):
        sf.write(self.src,np.zeros(12000,'f4'),44100,subtype='FLOAT')
        with self.assertRaises(ValueError):self.run_file()
        self.assertFalse(self.dst.exists());self.assert_clean()
    def test_readback_refusal(self):
        with patch.object(m,'scan',return_value=({},0.)):r=self.run_file()
        self.assertEqual(r['reason'],'STAGED_READBACK_MISMATCH');self.assertFalse(self.dst.exists());self.assert_clean()
    def test_racing_destination(self):
        real=m.os.link
        def race(a,b):Path(b).write_bytes(b'other writer');real(a,b)
        with patch.object(m.os,'link',side_effect=race):
            with self.assertRaises(FileExistsError):self.run_file()
        self.assertEqual(self.dst.read_bytes(),b'other writer');self.assert_clean()
    def test_callback_exception(self):
        def fail(k):raise RuntimeError('test callback')
        with self.assertRaises(RuntimeError):self.run_file(cancel=fail)
        self.assertFalse(self.dst.exists());self.assert_clean()
