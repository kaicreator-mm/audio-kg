"""Actual batch entry-point control-flow tests; no real corpus or GPU."""
import contextlib,hashlib,io,json,pathlib,sqlite3,tempfile,types,unittest
from unittest.mock import patch
import acoustic,unified as u
P=pathlib.Path
def sha(data):return hashlib.sha256(data).hexdigest()
class Test(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=P(t.name)
        self.profile=dict(u.DEFAULT_PROFILE,knowledge=False)
        self.data=[b'AAAA',b'CCCC']
        self.records=[]
        for i,data in enumerate(self.data):
            path=f'album/song{i}.wav';mtime='2026-01-01';size=len(data)
            sid=acoustic.stable_hash(self.profile['remote']+'\0'+path+'\0'+str(size)+'\0'+mtime)
            self.records.append({'id':sid,'path':path,'size':size,'mtime':mtime})
        self.expected={r['id']:sha(b) for r,b in zip(self.records,self.data)}
        self.cfg={'fixture':'pinned'};self.pid=u.identity('plan',self.cfg)
        self.x=types.SimpleNamespace(profile=self.profile,knowledge=None,mode='cpu',asr=[],root=self.d/'run',date=None,limit=1,synthetic_smoke=False,expected_plan=self.pid,manifest=self.d/'manifest.json',expected_content=self.d/'expected.json')
        self.write_manifest();self.write_map(self.expected)
        self.files={r['path']:b for r,b in zip(self.records,self.data)}
        self.calls=[];self.downloads=[]
    def write_manifest(self):
        self.x.manifest.write_text(json.dumps({'profile':'music-acoustic-v2','remote':self.profile['remote'],'audio':self.records}));self.x.manifest_sha256=sha(self.x.manifest.read_bytes())
    def write_map(self,m):
        self.x.expected_content.write_text(json.dumps(m));self.x.expected_content_sha256=sha(self.x.expected_content.read_bytes())
    def download(self,argv,timeout):
        name=str(argv[-2]).removeprefix(self.profile['remote'].rstrip('/')+'/');self.downloads.append(name)
        P(argv[-1]).write_bytes(self.files[name])
    def track(self,db,sid,src,work,x,cfg):
        self.calls.append(sid);h=acoustic.digest(src)
        self.assertEqual(h,self.expected[sid])
        with db:
            u.integrity.bind_source(db,sid,h)
            db.execute('INSERT INTO stage VALUES(?,?,?,?)',(h,'fixture','id','{}'))
        return h
    def run_batch(self):
        with patch('unified.guard'),patch('unified.plan_config',return_value=self.cfg),patch('unified.run',side_effect=self.download),patch('unified.track',side_effect=self.track),contextlib.redirect_stdout(io.StringIO()):
            return u.batch(self.x)
    def db(self):return sqlite3.connect(self.x.root/'observations.private.sqlite')
    def test_same_size_replacement(self):
        self.files[self.records[0]['path']]=b'BBBB';self.assertEqual(self.run_batch(),1)
        self.assertEqual(self.calls,[])
        with contextlib.closing(self.db()) as c:
            for table in ('source','stage','completion','completion_binding'):
                self.assertEqual(c.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
            self.assertEqual(c.execute('select status,error from attempt').fetchall(),[('FAILED','SourceContentMismatch')])
    def test_missing_extra_bad_expected(self):
        for m in ({}, {self.records[0]['id']:self.expected[self.records[0]['id']]}, self.expected|{'f'*64:'0'*64}, {r['id']:'bad' for r in self.records}):
            self.write_map(m)
            with self.assertRaises(ValueError):self.run_batch()
            self.assertFalse(self.x.root.exists())
        self.assertEqual(self.downloads,[])
    def test_duplicate_keys(self):
        r=self.records[0]['id'];self.x.expected_content.write_text('{"'+r+'":"'+self.expected[r]+'","'+r+'":"'+self.expected[r]+'"}')
        self.x.expected_content_sha256=sha(self.x.expected_content.read_bytes())
        with self.assertRaisesRegex(ValueError,'duplicate JSON key'):self.run_batch()
        self.assertFalse(self.x.root.exists())
    def test_map_pin_drift(self):
        self.x.expected_content.write_text(json.dumps(self.expected|{self.records[0]['id']:sha(b'BBBB')}))
        with self.assertRaisesRegex(ValueError,'pin mismatch'):self.run_batch()
        self.assertFalse(self.x.root.exists())
    def test_manifest_pin_drift(self):
        self.x.manifest.write_text(self.x.manifest.read_text()+' ')
        with self.assertRaisesRegex(ValueError,'pin mismatch'):self.run_batch()
        self.assertEqual(self.downloads,[])
    def test_plan_drift(self):
        self.x.expected_plan='0'*64
        with self.assertRaisesRegex(ValueError,'plan drift'):self.run_batch()
        self.assertEqual(self.downloads,[])
    def test_valid_partial_resume_and_noop(self):
        self.assertEqual(self.run_batch(),0);self.assertEqual(len(self.calls),1)
        self.assertEqual(self.run_batch(),0);self.assertEqual(len(self.calls),2)
        self.assertEqual(self.run_batch(),0);self.assertEqual(len(self.calls),2)
        self.assertEqual(len(self.downloads),2)
        with contextlib.closing(self.db()) as c:
            self.assertEqual(dict(c.execute('select source_id,content_sha from completion')),self.expected)
    def test_partial_wrong_next_preserves_first(self):
        self.assertEqual(self.run_batch(),0)
        self.files[self.records[1]['path']]=b'DDDD'
        self.assertEqual(self.run_batch(),1);self.assertEqual(len(self.calls),1)
        with contextlib.closing(self.db()) as c:
            self.assertEqual(c.execute('select count(*) from completion').fetchone()[0],1)
            self.assertEqual(c.execute('select count(*) from stage').fetchone()[0],1)
    def test_existing_wrong_content_before_skip(self):
        self.assertEqual(self.run_batch(),0)
        with contextlib.closing(self.db()) as c:
            with c:c.execute('update completion set content_sha=?',('0'*64,))
        with self.assertRaises(u.SourceContentMismatch):self.run_batch()
        self.assertEqual(len(self.downloads),1)
    def test_size_drift_fails_closed(self):
        self.files[self.records[0]['path']]=b'AB'
        self.assertEqual(self.run_batch(),1);self.assertEqual(self.calls,[])
if __name__=='__main__':unittest.main()
