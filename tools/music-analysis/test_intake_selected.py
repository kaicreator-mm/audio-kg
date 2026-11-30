import unittest,tempfile,pathlib,hashlib,types,json
from intake_selected import validate_scope,collect,publish,pinned
P=pathlib.Path
def sha(b):return hashlib.sha256(b).hexdigest()
class Test(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=P(self.temp.name)
  self.payload=[bytes([i])*4 for i in range(6)]
  self.rows=[{'id':sha(str(i).encode()),'path':f'{i}/song.wav','size':4,'mtime':'2026-01-01'} for i in range(6)]
  self.history={'a'*64:sha(b'old1'),'b'*64:sha(b'old2')}
  self.profile={'remote':'fixture:music'}
  self.proposal={'status':'METADATA_PROPOSAL_ONLY_NO_INTAKE_AUTHORITY','inventory_sha256':'c'*64,'selected':self.rows,'rights':'PENDING_INDEPENDENT_SCOPE','expected_content':None}
  self.rights={'format':'private-source-rights-scope/1','purpose':'DOWNLOAD_ONLY_HASH_INTAKE','profile_sha256':'d'*64,'proposal_sha256':'e'*64,'history_sha256':'f'*64,'review_receipt_sha256':'1'*64,'sources':{r['id']:{'decision':'AUTHORIZED_PRIVATE_HASH_INTAKE','evidence_sha256':'2'*64} for r in self.rows}}
  self.u=types.SimpleNamespace(lp=types.SimpleNamespace(validate=lambda p:p),validated_manifest=lambda m,p:m['audio'])
 def scope(self):
  return validate_scope(self.u,self.profile,self.proposal,self.history,self.rights,'d'*64,'e'*64,'f'*64,'1'*64)
 def download(self,r,p):p.write_bytes(self.payload[self.rows.index(r)])
 def test_scope_and_success(self):
  _,m,rows=self.scope();expected=collect(rows,self.history,self.root,lambda:None,self.download)
  self.assertEqual(expected,{r['id']:sha(b) for r,b in zip(self.rows,self.payload)})
  self.assertEqual(list(self.root.iterdir()),[])
  out=self.root/'result';receipt=publish(self.root,out,m,expected,{'test':'fixture'})
  self.assertEqual(receipt['selected_sources'],6);self.assertEqual(json.loads((out/'expected.private.json').read_text()),expected)
  self.assertEqual(set(p.name for p in out.iterdir()),{'expected.private.json','manifest.private.json','receipt.private.json'})
  with self.assertRaises(ValueError):publish(self.root,out,m,expected,{})
 def test_missing_right(self):
  self.rights['sources'].pop(self.rows[-1]['id'])
  with self.assertRaises(ValueError):self.scope()
 def test_wrong_scope(self):
  self.rights['review_receipt_sha256']='3'*64
  with self.assertRaises(ValueError):self.scope()
 def test_duplicate_history(self):
  self.payload[2]=b'old1'
  with self.assertRaisesRegex(ValueError,'duplicate content'):collect(self.rows,self.history,self.root,lambda:None,self.download)
  self.assertEqual(list(self.root.iterdir()),[])
 def test_duplicate_within_batch(self):
  self.payload[2]=self.payload[0]
  with self.assertRaisesRegex(ValueError,'duplicate content'):collect(self.rows,self.history,self.root,lambda:None,self.download)
  self.assertEqual(list(self.root.iterdir()),[])
 def test_size_drift(self):
  self.payload[3]=b'x'
  with self.assertRaisesRegex(ValueError,'size drift'):collect(self.rows,self.history,self.root,lambda:None,self.download)
  self.assertEqual(list(self.root.iterdir()),[])
 def test_partial_failure_cleanup(self):
  def fail(r,p):
   self.download(r,p)
   if r==self.rows[3]:raise RuntimeError('download failure')
  with self.assertRaises(RuntimeError):collect(self.rows,self.history,self.root,lambda:None,fail)
  self.assertEqual(list(self.root.iterdir()),[])
 def test_guard_stops(self):
  called=[]
  def guard():
   called.append(1)
   if len(called)==5:raise RuntimeError('WINDOW_CLOSED')
  with self.assertRaises(RuntimeError):collect(self.rows,self.history,self.root,guard,self.download)
  self.assertEqual(len(called),5);self.assertEqual(list(self.root.iterdir()),[])
 def test_raw_pin_duplicate_keys(self):
  p=self.root/'data.json';p.write_bytes(b'{"a":1}')
  self.assertEqual(pinned(p,sha(p.read_bytes())),{'a':1})
  with self.assertRaises(ValueError):pinned(p,'0'*64)
  p.write_bytes(b'{"a":1,"a":2}')
  with self.assertRaisesRegex(ValueError,'duplicate JSON key'):pinned(p,sha(p.read_bytes()))
 def test_duplicate_old_source(self):
  self.history[self.rows[0]['id']]=self.history.pop('a'*64)
  with self.assertRaises(ValueError):self.scope()
if __name__=='__main__':unittest.main()
