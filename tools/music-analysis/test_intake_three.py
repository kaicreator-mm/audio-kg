import copy,hashlib,tempfile,pathlib,unittest,types
import intake_three as i
H=lambda x:hashlib.sha256(x.encode()).hexdigest()
class Test(unittest.TestCase):
    def setUp(self):
        self.profile={'remote':'bba_gdrive:Music/MM/audio'}
        self.u=types.SimpleNamespace(lp=types.SimpleNamespace(validate=lambda x:x),validated_manifest=lambda m,p:m['audio'])
        self.selected=[{'id':H('source'+str(x)),'path':str(x)+'.mp3','size':1,'mtime':'2026-01-01T00:00:00Z'} for x in range(3)]
        self.proposal={'status':'METADATA_PROPOSAL_ONLY_NO_INTAKE_AUTHORITY','inventory_sha256':H('inventory'),'selected':self.selected,'rights':'external','expected_content':None}
        self.history={H('old'+str(x)):H('oldbytes'+str(x)) for x in range(8)}
        self.pins=[H(k) for k in ('p','proposal','h','review')]
        p,q,h,r=self.pins
        self.rights={'format':'private-source-rights-scope/1','purpose':'DOWNLOAD_ONLY_HASH_INTAKE','profile_sha256':p,'proposal_sha256':q,'history_sha256':h,'review_receipt_sha256':r,'sources':{v['id']:{'decision':'AUTHORIZED_PRIVATE_HASH_INTAKE','evidence_sha256':H('rights'),'provider_id':'id'+str(k),'observed_version':v['mtime']} for k,v in enumerate(self.selected)}}
    def validate(self):return i.validate_scope(self.u,self.profile,self.proposal,self.history,self.rights,*self.pins)
    def test_exact_three(self):self.assertEqual(len(self.validate()[2]),3)
    def test_wrong_cohort(self):
        self.proposal['selected']=self.selected[:2]
        with self.assertRaises(ValueError):self.validate()
    def test_wrong_history(self):
        self.history.pop(next(iter(self.history)))
        with self.assertRaises(ValueError):self.validate()
    def test_authority_drift(self):
        self.rights['proposal_sha256']=H('wrong')
        with self.assertRaises(ValueError):self.validate()
    def test_duplicate_provider(self):
        v=list(self.rights['sources'].values());v[0]['provider_id']=v[1]['provider_id']
        with self.assertRaises(ValueError):self.validate()
    def test_stat(self):
        r=self.selected[0];a=self.rights['sources'][r['id']]
        s={'IsDir':False,'Size':r['size'],'ID':a['provider_id'],'ModTime':r['mtime']}
        i.verify_provider_stat(r,a,s)
        for k,v in [('ID','other'),('Size',2),('ModTime','changed'),('IsDir',True)]:
            with self.assertRaises(ValueError):i.verify_provider_stat(r,a,s|{k:v})
    def test_collect_and_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)
            e=i.collect(self.selected,self.history,p,lambda:None,lambda r,f:f.write_bytes(r['path'][0].encode()))
            self.assertEqual(len(e),3);self.assertEqual(list(p.iterdir()),[])
            with self.assertRaises(ValueError):i.collect(self.selected,self.history,p,lambda:None,lambda r,f:f.write_bytes(b'a'))
            self.assertEqual(list(p.iterdir()),[])
    def test_publish_fresh(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);e={r['id']:H(r['path']) for r in self.selected};out=p/'out'
            receipt=i.publish(p,out,{'audio':self.selected},e,{})
            self.assertEqual(receipt['selected_sources'],3)
            with self.assertRaises(ValueError):i.publish(p,out,{},e,{})
if __name__=='__main__':unittest.main()
