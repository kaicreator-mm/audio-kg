"""Operator harness for the engine's GPU-mode differential, without a GPU or
the producer: the ledger comparison on real sqlite files, and the orchestration
behind fake engines. The real run is the experiment itself."""
import contextlib,sqlite3,tempfile,time,unittest,pathlib
import engine_gpu_differential as g
P=pathlib.Path
H='h'*64
class Compare(unittest.TestCase):
    def ledgers(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);d=P(t.name);out=[]
        for n in ('a','b'):
            db=sqlite3.connect(d/(n+'.sqlite'));self.addCleanup(db.close)
            db.executescript('CREATE TABLE stage (content_sha TEXT,name TEXT,identity TEXT,payload TEXT);CREATE TABLE attempt (source TEXT,stage TEXT,status TEXT,detail TEXT,time REAL,PRIMARY KEY(source,stage));CREATE TABLE engine_provenance (c1 TEXT,c2 TEXT,c3 TEXT,c4 TEXT,c5 TEXT,c6 TEXT,c7 TEXT,c8 TEXT,c9 TEXT,c10 TEXT,c11 REAL);')
            out.append(db)
        return out
    def test_time_columns_are_not_compared(self):
        a,b=self.ledgers()
        for db in (a,b):
            db.execute('INSERT INTO stage VALUES(?,?,?,?)',(H,'acoustic','i','{}'));db.execute('INSERT INTO attempt VALUES(?,?,?,?,?)',('source','acoustic','REUSED',None,time.time()));db.execute('INSERT INTO engine_provenance VALUES(?,?,?,?,?,?,?,?,?,?,?)',tuple('x'*10)+(time.time(),))
        z=g.compare_ledgers(a,b)
        self.assertTrue(all(v['equal'] for v in z.values()),z)
        self.assertEqual((z['stage']['rows_a'],z['attempt']['rows_a'],z['completion']['rows_a']),(1,1,None))   # a missing table on both sides is equal
        self.assertEqual(g.statuses(a),['REUSED'])
    def test_any_other_difference_is_found(self):
        a,b=self.ledgers()
        a.execute('INSERT INTO stage VALUES(?,?,?,?)',(H,'acoustic','i','{"a":1}'));b.execute('INSERT INTO stage VALUES(?,?,?,?)',(H,'acoustic','i','{"a":2}'))
        z=g.compare_ledgers(a,b)
        self.assertEqual([k for k,v in z.items() if not v['equal']],['stage'])
        a.execute('INSERT INTO attempt VALUES(?,?,?,?,?)',('s','acoustic','DONE',None,1.0))
        z=g.compare_ledgers(a,b);self.assertEqual(sorted(k for k,v in z.items() if not v['equal']),['attempt','stage'])   # a table on one side only
PAY_A='{"engine":"original"}';PAY_B='{"engine":"served"}'
class Simple:
    def __init__(self):self.served={}
class Engine:
    def __init__(self):self.on=False;self.s=Simple();self.serve_equal=True;self.write_provenance=True
    @contextlib.contextmanager
    def serving(self,run):
        self.on=True
        try:yield self.s
        finally:self.on=False
class Unified:
    """Stands in for unified: a one-stage track that reuses what a ledger holds."""
    def __init__(self,eng):self.eng=eng;self.calls=0
    def open_db(self,path):
        db=sqlite3.connect(path);db.executescript('CREATE TABLE stage (content_sha TEXT,name TEXT,identity TEXT,payload TEXT);CREATE TABLE attempt (source TEXT,stage TEXT,status TEXT,detail TEXT,time REAL,PRIMARY KEY(source,stage));CREATE TABLE engine_provenance (c1 TEXT,c2 TEXT,c3 TEXT,c4 TEXT,c5 TEXT,c6 TEXT,c7 TEXT,c8 TEXT,c9 TEXT,c10 TEXT,c11 REAL);')
        return db
    def track(self,db,source_id,src,work,x,cfg):
        self.calls+=1;assert P(work).is_dir()
        have=db.execute('SELECT payload FROM stage WHERE content_sha=?',(source_id,)).fetchone();eng=self.eng
        if have:payload,status=have[0],'REUSED'   # reuse returns the stored payload whatever the engine
        else:
            payload,status=((PAY_B if eng.on else PAY_A),'DONE') if not eng.serve_equal else (PAY_A,'DONE')
            db.execute('INSERT INTO stage VALUES(?,?,?,?)',(source_id,'acoustic','i',payload))
        db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source_id,'acoustic',status,None,time.time()))
        if eng.on and eng.write_provenance and not db.execute('SELECT count(*) FROM engine_provenance').fetchone()[0]:
            db.execute('INSERT INTO engine_provenance VALUES(?,?,?,?,?,?,?,?,?,?,?)',('h','source','stage-major-resident/1','plan','cfg','head','tree','root','{}','["acoustic"]',time.time()))
        db.commit();eng.s.served[H]={'acoustic'};return H
class Orchestration(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=P(t.name);self.work=self.d/'work';self.work.mkdir()
        self.eng=Engine();self.uni=Unified(self.eng)
    def run_it(self,serve_equal=True):
        self.eng.serve_equal=serve_equal
        return g.differential(self.uni,self.eng,run=object(),x=None,cfg={},src=self.d/'song.wav',work=self.work)
    def test_identical_ledgers_and_cross_reuse(self):
        z=self.run_it()
        self.assertEqual(set(z),{'source_id','engines','tables','provenance','after_cross_reuse'})
        self.assertTrue(all(v['equal'] for k,v in z['tables'].items() if k!='engine_provenance'),z['tables'])   # provenance is in the served ledger only at this point
        self.assertFalse(z['tables']['engine_provenance']['equal'])
        self.assertTrue(all(v['equal'] for v in z['after_cross_reuse']['tables'].values()),z['after_cross_reuse'])
        self.assertEqual((z['engines']['original']['attempt_statuses'],z['engines']['served']['attempt_statuses']),(['DONE'],['DONE']))
        self.assertEqual((z['after_cross_reuse']['attempt_statuses_a'],z['after_cross_reuse']['attempt_statuses_b']),(['REUSED'],['REUSED']))
        self.assertEqual(z['engines']['served']['served'],['acoustic']);self.assertEqual(z['provenance']['engine'],'stage-major-resident/1')
        self.assertEqual(self.uni.calls,6)
        self.assertEqual(len([p for p in self.work.iterdir() if p.is_dir() and p.name.startswith('work-')]),6)   # a fresh work directory per call
        self.assertEqual(sorted(p.name for p in self.work.iterdir() if p.suffix=='.sqlite'),['original.sqlite','served.sqlite'])
    def test_difference_is_reported_not_retried(self):
        z=self.run_it(serve_equal=False)
        self.assertEqual(z['difference'],{'tables':['stage']});self.assertEqual(self.uni.calls,2);self.assertTrue(z['tables']['engine_provenance']['equal'] is False)   # not counted before cross reuse;self.assertNotIn('after_cross_reuse',z)   # stops at the first difference
    def test_missing_provenance_refused(self):
        self.eng.write_provenance=False
        with self.assertRaisesRegex(ValueError,'provenance'):self.run_it()
if __name__=='__main__':unittest.main()
