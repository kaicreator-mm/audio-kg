import tempfile,pathlib,unittest,os,hashlib,copy,json,types,contextlib,io,sqlite3
from unittest.mock import patch
import local_source as ls,unified as u
P=pathlib.Path
class Test(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=P(t.name)
  self.root=self.d/'disk';self.root.mkdir()
  self.file=self.root/'album'/'song.wav';self.file.parent.mkdir();self.file.write_bytes(b'ABCD')
  self.p=u.lp.validate(dict(u.DEFAULT_PROFILE,id='fixture-local',remote='localdisk:'+str(self.root),source_kind='local'))
 def test_inventory_read_copy(self):
  m,stats=ls.inventory(self.p);self.assertEqual(stats['eligible_files'],1)
  r=u.validated_manifest(m,self.p)[0]
  dst=self.d/'private-copy';self.assertEqual(ls.read_record(self.p,r,dst),hashlib.sha256(b'ABCD').hexdigest());self.assertEqual(dst.read_bytes(),b'ABCD');self.assertEqual(self.file.read_bytes(),b'ABCD')
 def test_symlinks_and_root(self):
  (self.root/'alias.wav').symlink_to(self.file);(self.root/'alias_dir').symlink_to(self.file.parent,target_is_directory=True)
  m,s=ls.inventory(self.p);self.assertEqual(len(m['audio']),1)
  alias=self.d/'alias';alias.symlink_to(self.root,target_is_directory=True)
  with self.assertRaises(OSError):ls.inventory(dict(self.p,remote='localdisk:'+str(alias)))
  r=m['audio'][0];self.file.unlink();self.file.symlink_to(self.d/'outside.wav')
  with self.assertRaises(OSError):ls.read_record(self.p,r)
 def test_drift_and_traversal(self):
  r=ls.inventory(self.p)[0]['audio'][0];self.file.write_bytes(b'ABCDE')
  with self.assertRaises(ValueError):ls.read_record(self.p,r)
  for name in ('../song.wav','/tmp/song.wav','album//song.wav','album/./song.wav','album/no.txt'):
   with self.assertRaises(ValueError):ls.read_record(self.p,dict(r,path=name))
 def test_inventory_budget(self):
  with self.assertRaises(ValueError):ls.inventory(self.p,1)
 def test_explicit_local_kind(self):
  p=dict(self.p);p.pop('source_kind')
  with self.assertRaises(ValueError):u.lp.validate(p)
  for remote in ('localdisk:/','localdisk:relative','localdisk:/tmp/../etc'):
   with self.assertRaises(ValueError):u.lp.validate(dict(self.p,remote=remote))
 def test_same_metadata_changed_bytes(self):
  r=ls.inventory(self.p)[0]['audio'][0];st=self.file.stat();self.file.write_bytes(b'WXYZ');os.utime(self.file,ns=(st.st_atime_ns,st.st_mtime_ns))
  self.assertNotEqual(ls.read_record(self.p,r),hashlib.sha256(b'ABCD').hexdigest())
 def test_special_file_skip(self):
  os.mkfifo(self.root/'pipe.wav');m,_=ls.inventory(self.p);self.assertEqual(len(m['audio']),1)
class RealCPU(unittest.TestCase):
 def test_local_actual_batch_partial_noop_and_drift(self):
  import numpy as np,soundfile as sf
  from knowledge_consumption import runtime
  with tempfile.TemporaryDirectory() as tmp:
   d=P(tmp);source=d/'disk';source.mkdir();p=u.lp.validate(dict(u.DEFAULT_PROFILE,id='local-cpu-fixture',remote='localdisk:'+str(source),source_kind='local',knowledge=True))
   t=np.arange(3*22050)/22050
   for i,notes in enumerate(((261.626,329.628,391.995),(293.665,349.228,440))):
    sf.write(source/f'tone{i}.wav',sum(.12*np.sin(2*np.pi*f*t) for f in notes),22050)
   manifest,_=ls.inventory(p);ordered=u.validated_manifest(manifest,p);expected={r['id']:ls.read_record(p,r) for r in ordered}
   m=d/'manifest.json';m.write_text(json.dumps(manifest));e=d/'expected.json';e.write_text(json.dumps(expected));k=runtime.load()
   x=types.SimpleNamespace(profile=p,knowledge=k,mode='cpu',asr=[],root=d/'private-run',date=None,limit=1,synthetic_smoke=False,gpu_root=None,omni_root=None,manifest=m,manifest_sha256=u.acoustic.digest(m),expected_content=e,expected_content_sha256=u.acoustic.digest(e))
   cfg=u.plan_config(x);x.expected_plan=u.identity('plan',cfg)
   original=u.run
   def run(args,timeout=180):
    self.assertNotEqual(args[0],'rclone');return original(args,timeout)
   def verify():
    with contextlib.closing(sqlite3.connect((x.root/'observations.private.sqlite').as_uri()+'?mode=ro',uri=True)) as c:
     self.assertEqual(c.execute('pragma integrity_check').fetchall(),[('ok',)])
     for sid,h in c.execute('select source_id,content_sha from completion'):
      self.assertEqual(expected[sid],h);self.assertTrue(u.verify_completion(c,sid,x.expected_plan,k,p,'cpu',[],cfg))
     return c.execute('select count(*) from completion').fetchone()[0],c.execute('select count(*) from stage').fetchone()[0]
   with patch('unified.run',side_effect=run),patch('unified.track',wraps=u.track) as spy,contextlib.redirect_stdout(io.StringIO()):
    self.assertEqual(u.batch(x),0);self.assertEqual(verify(),(1,4))
    second=source/ordered[1]['path'];raw=second.read_bytes();st=second.stat();changed=bytearray(raw);changed[-1]^=1;second.write_bytes(changed);os.utime(second,ns=(st.st_atime_ns,st.st_mtime_ns))
    self.assertEqual(u.batch(x),1);self.assertEqual(spy.call_count,1);self.assertEqual(verify(),(1,4))
    second.write_bytes(raw);os.utime(second,ns=(st.st_atime_ns,st.st_mtime_ns))
    self.assertEqual(u.batch(x),0);self.assertEqual(verify(),(2,8));self.assertEqual(u.batch(x),0);self.assertEqual(spy.call_count,2)
   self.assertEqual({r['id']:ls.read_record(p,r) for r in ordered},expected)
   self.assertEqual(list((x.root/'work').iterdir()),[])
   x.root=source/'not-allowed'
   with self.assertRaisesRegex(ValueError,'disjoint'):u.batch(x)
   self.assertFalse(x.root.exists())
if __name__=='__main__':unittest.main()
