import pathlib,tempfile,unittest,hashlib
from prepare_runtime import acquire,marker,package_check
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.r=pathlib.Path(self.t.name);self.p=self.r/'asset';self.data=b'valid-data';self.h=hashlib.sha256(self.data).hexdigest()
 def test_resume_and_verify(self):
  part=self.p.with_suffix('.part');part.write_bytes(b'valid-')
  def fetch(p,u):self.assertEqual(p.read_bytes(),b'valid-');p.write_bytes(self.data)
  self.assertEqual(acquire(self.p,'https://example.test/asset',self.h,fetch),'VERIFIED_DOWNLOADED')
  self.assertEqual(acquire(self.p,'https://example.test/asset',self.h,lambda *a:self.fail()),'VERIFIED_EXISTING')
 def test_partial_failure_retained(self):
  def fail(p,u):p.write_bytes(b'valid-');raise RuntimeError('interrupted')
  with self.assertRaises(RuntimeError):acquire(self.p,'https://example.test/asset',self.h,fail)
  self.assertFalse(self.p.exists());self.assertTrue(self.p.with_suffix('.part').exists())
 def test_hash_mismatch(self):
  with self.assertRaises(ValueError):acquire(self.p,'https://example.test/asset',self.h,lambda p,u:p.write_bytes(b'bad'))
  self.assertFalse(self.p.exists());self.assertEqual(self.p.with_suffix('.part').read_bytes(),b'bad')
 def test_bad_existing_no_overwrite(self):
  self.p.write_bytes(b'bad')
  with self.assertRaises(ValueError):acquire(self.p,'https://example.test/asset',self.h,lambda *a:self.fail())
 def test_promote_complete_partial(self):
  self.p.with_suffix('.part').write_bytes(self.data)
  self.assertEqual(acquire(self.p,'https://example.test/asset',self.h,lambda *a:self.fail()),'PROMOTED_COMPLETE_PARTIAL')
 def test_pin_and_symlink(self):
  with self.assertRaises(ValueError):acquire(self.p,'http://example.test','0'*64)
  self.p.symlink_to(self.r/'missing')
  with self.assertRaises(ValueError):acquire(self.p,'https://example.test',self.h)
 def test_package_variant(self):
  package_check({'torch':'2.8.0+cu126'},{'torch':'2.8.0+cu126'})
  with self.assertRaises(ValueError):package_check({'torch':'2.8.0+cu126'},{'torch':'2.8.0'})
 def test_root_ownership(self):
  marker(self.r,'whisper',True);marker(self.r,'whisper',True)
  with self.assertRaises(ValueError):marker(self.r,'omni',True)
 def test_existing_root_no_mutation(self):
  self.p.write_bytes(b'old')
  with self.assertRaises(ValueError):marker(self.r,'whisper',True)
  self.assertEqual(list(self.r.iterdir()),[self.p])
if __name__=='__main__':unittest.main()
