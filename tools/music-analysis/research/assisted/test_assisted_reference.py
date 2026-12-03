"""Synthetic regressions; no private data or inference."""
import copy, json, tempfile, unittest
from pathlib import Path
import assisted_reference as a
def h(i): return f'{i:064x}'
class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.p=Path(self.tmp.name)
        self.units=[dict(unit=h(i),clip_sha256=h(100+i),filename=h(i)+'.wav',duration_ms=20000,reference_status='UNANNOTATED') for i in range(1,45)]
        self.m=self.dump('m.json',dict(status='READY_FOR_QUALIFIED_BLIND_LISTENING_NOT_ANNOTATED',units=self.units));self.pin=a.digest(self.m.read_bytes())
        self.scope=self.dump('s.json',dict(format='assisted-scope/1',manifest_sha256=self.pin,units=[u['unit'] for u in self.units[:32]]))
        self.v={'state':'TEXT','text':'synthetic'}
    def dump(self,name,x):
        p=self.p/name;p.write_text(json.dumps(x));return p
    def candidate(self,name,provider,value=None,unit=None,role='lyrics'):
        u=unit or self.units[0]
        return self.dump(name,dict(format='independent-candidate/1',role=role,manifest_sha256=self.pin,provider=provider,model='fixture',run_id='synthetic',units=[dict(unit=u['unit'],clip_sha256=u['clip_sha256'],value=value or self.v)]))
    def prepare(self,*files,role='lyrics'):
        return a.prepare(self.m,self.pin,self.scope,role,files)
    def test_agreement(self):
        b=self.prepare(self.candidate('a','A'),self.candidate('b','B'));self.assertEqual(b['units'][0]['agreement'],'AGREE');self.assertEqual(b['units'][1]['agreement'],'INSUFFICIENT')
    def test_disagreement(self):
        b=self.prepare(self.candidate('a','A'),self.candidate('b','B',{'state':'TEXT','text':'different'}));self.assertEqual(b['units'][0]['agreement'],'DISAGREE')
    def test_scope_and_hash(self):
        for u in (self.units[-1],dict(self.units[0],clip_sha256=h(999))):
            with self.assertRaises(ValueError):self.prepare(self.candidate('a','A',unit=u))
    def test_duplicate_provider(self):
        f=self.candidate('a','A')
        with self.assertRaises(ValueError):self.prepare(f,f)
    def test_review(self):
        b=self.prepare();bp=a.digest(self.dump('b',b).read_bytes());u=self.units[0]
        d=dict(format='assisted-human/1',mode='author',role='lyrics',bundle_sha256=bp,author_sha256=None,identifier='A',qualification='synthetic',acceptedClaims=0,units=[dict(unit=u['unit'],clip_sha256=u['clip_sha256'],listened=True,uncertain=False,notes='',value=self.v,decision='DRAFT')])
        self.assertEqual(a.validate(b,bp,d)['rows'],1)
        ap=a.digest(self.dump('d',d).read_bytes());v=copy.deepcopy(d);v.update(mode='review',identifier='B',author_sha256=ap);v['units'][0]['decision']='CONFIRM'
        self.assertEqual(a.validate(b,bp,v,d,ap)['rows'],1)
        v['units'][0]['value']['text']='different'
        with self.assertRaises(ValueError):a.validate(b,bp,v,d,ap)
        v['units'][0]['decision']='CORRECT';self.assertEqual(a.validate(b,bp,v,d,ap)['rows'],1)
        v['identifier']='A'
        with self.assertRaises(ValueError):a.validate(b,bp,v,d,ap)
        d['units'][0]['listened']=False
        with self.assertRaises(ValueError):a.validate(b,bp,d)
    def test_music(self):
        v={'intervals':[dict(start_ms=0,end_ms=20000,state='TRIAD',label='C:maj')]}
        self.assertEqual(self.prepare(self.candidate('m','A',v,role='music'),role='music')['units'][0]['candidates'][0]['value'],v)
        v['intervals'][0]['end_ms']=19999
        with self.assertRaises(ValueError):a.valid_value('music',v)
if __name__=='__main__':unittest.main()
