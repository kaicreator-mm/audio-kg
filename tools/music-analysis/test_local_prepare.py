import unittest,tempfile,pathlib,types,hashlib,json
from local_prepare import select,publish,private_root,pinned
P=pathlib.Path
class Test(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=P(t.name)
  self.ids=['a'*64,'b'*64];self.hashes=['c'*64,'d'*64]
  self.profile={'remote':'localdisk:/synthetic','source_kind':'local'}
  self.inv={'profile':'music-acoustic-v2','remote':self.profile['remote'],'audio':[{'id':i} for i in self.ids]}
  self.u=types.SimpleNamespace(validated_manifest=lambda m,p:m['audio'])
  self.local=types.SimpleNamespace(MAX_ENTRIES=100000,read_record=lambda p,r:self.hashes[self.ids.index(r['id'])])
 def test_selection(self):
  m,h=select(self.u,self.local,self.profile,self.inv,self.ids,[],lambda:None)
  self.assertEqual(h,dict(zip(self.ids,self.hashes)))
  out=self.root/'result';r=publish(self.root,out,{'manifest.private.json':m,'expected.private.json':h},{'status':'fixture'})
  self.assertEqual(r['acceptedClaims'],0);self.assertEqual(json.loads((out/'expected.private.json').read_text()),h)
  with self.assertRaises(ValueError):publish(self.root,out,{}, {})
 def test_duplicate_and_unknown(self):
  for ids,known in [(self.ids+[self.ids[0]],[]),(['0'*64],[]),(self.ids,[self.hashes[0]])]:
   with self.assertRaises(ValueError):select(self.u,self.local,self.profile,self.inv,ids,known,lambda:None)
  self.hashes[1]=self.hashes[0]
  with self.assertRaises(ValueError):select(self.u,self.local,self.profile,self.inv,self.ids,[],lambda:None)
 def test_guard_failure(self):
  calls=[]
  def guard():
   calls.append(1)
   if len(calls)>1:raise RuntimeError('guard')
  with self.assertRaises(RuntimeError):select(self.u,self.local,self.profile,self.inv,self.ids,[],guard)
  self.assertEqual(list(self.root.iterdir()),[])
 def test_disjoint(self):
  s=self.root/'source';s.mkdir()
  with self.assertRaises(ValueError):private_root(self.root,s)
  with self.assertRaises(ValueError):private_root(s,s)
 def test_pins(self):
  p=self.root/'x.json';p.write_bytes(b'["a"]');h=hashlib.sha256(p.read_bytes()).hexdigest()
  self.assertEqual(pinned(p,h),['a'])
  with self.assertRaises(ValueError):pinned(p,'0'*64)
if __name__=='__main__':unittest.main()
