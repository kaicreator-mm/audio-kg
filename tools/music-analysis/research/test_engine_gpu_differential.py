"""Operator harness for the engine's GPU-mode differential, without a GPU or
the producer: the ledger comparison on real sqlite files, and the orchestration
behind fake engines. The real run is the experiment itself."""
import contextlib,hashlib,io,json,os,shutil,sqlite3,sys,tempfile,time,types,unittest,pathlib
from unittest import mock
import engine_gpu_differential as g
P=pathlib.Path
H='h'*64
THREADS={k:'1' for k in g.THREAD_KEYS}
class ChildEnvironment(unittest.TestCase):
    """The thread variables are read from the run's own launch records, the way the supervisor writes them."""
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=P(t.name)/'run';self.root.mkdir()
    def launch(self,phase,env,extra=()):
        d=self.root/('phase-'+phase);d.mkdir();(d/'manager-launch.json').write_text(json.dumps({'unit':'akg-integrated-x.service','command':['systemd-run','--property=MemoryMax=1',*('--setenv='+k+'='+v for k,v in env.items()),*extra],'launch_ns':1}),encoding='utf-8');return d
    def test_none_without_a_launch_record(self):
        self.assertIsNone(g.child_environment(self.root))
        self.assertIsNone(g.child_environment(self.root/'absent'))
        (self.root/'phase-cpu').mkdir();self.assertIsNone(g.child_environment(self.root),'a phase directory without its record')
    def test_thread_variables_only_and_every_phase_must_agree(self):
        a=self.launch('cpu',THREADS|{'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1','NUMBA_CACHE_DIR':'/x/numba-cache'})
        self.launch('whisper',THREADS|{'CUDA_VISIBLE_DEVICES':'0'},extra=[ '--property=Type=exec','python','-B','child.py'])
        self.assertEqual(g.child_environment(self.root),(THREADS,['phase-cpu','phase-whisper']))
        (a/'manager-launch.json').write_text(json.dumps({'command':['systemd-run','--setenv=OMP_NUM_THREADS=1','--setenv=OPENBLAS_NUM_THREADS=2']}),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'different thread variables'):g.child_environment(self.root)
    def test_adopt_before_the_libraries_load_and_refuse_what_is_not_a_count(self):
        before=os.environ.copy()
        def restore():os.environ.clear();os.environ.update(before)
        self.addCleanup(restore)
        g.adopt_threads(THREADS)
        self.assertEqual({k:os.environ.get(k) for k in THREADS},THREADS)
        for bad in ({**THREADS,'OMP_NUM_THREADS':None},{**THREADS,'OMP_NUM_THREADS':'0'},{**THREADS,'OMP_NUM_THREADS':'two'},{k:v for k,v in THREADS.items() if k!='MKL_NUM_THREADS'}):
            with self.subTest(bad=bad),self.assertRaisesRegex(ValueError,'thread variables of the run'):g.adopt_threads(bad)
    def test_pools_follow_the_run_not_the_host(self):
        self.assertTrue(g.pools_follow(THREADS,[('openblas',1)]))
        self.assertTrue(g.pools_follow(THREADS,[('openblas',1),('openmp',1)]))
        self.assertTrue(g.pools_follow(THREADS|{'MKL_NUM_THREADS':'4'},[('openblas',1),('mkl',4)]))
        self.assertFalse(g.pools_follow(THREADS,[('openblas',16)]))   # the first run's condition
        self.assertFalse(g.pools_follow(THREADS,[]))
        self.assertFalse(g.pools_follow(THREADS,[('openblas',None)]))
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
@unittest.skipIf(os.name!='posix','the private directory modes main() requires are POSIX only')
class Main(unittest.TestCase):
    """main() as the operator runs it, with a fake producer and the fake engine
    above: argument parsing, pins, the per-track loop, the report and the exit
    codes. These tests stop short of nothing in main(); the orchestration tests
    alone left two main()-only defects unseen (review #225, finding P2-1)."""
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=P(t.name).resolve()
        self.eng=Engine();uni=Unified(self.eng);self.uni=uni;uni.plan_config=lambda xx:{'mode':'gpu'};uni.identity=lambda kind,cfg:'i'*64
        self.fx=self.d/'fixtures';self.fx.mkdir();self.tracks={};self.files=[]
        for sid in ('synthetic-a','synthetic-b'):
            p=self.fx/(sid+'.wav');p.write_bytes(sid.encode()*9);self.tracks[hashlib.sha256(p.read_bytes()).hexdigest()]={'id':sid};self.files.append({'id':sid,'file':sid+'.wav'})
        self.write_manifest=lambda:(self.fx/'manifest.json').write_text(json.dumps({'files':self.files}),encoding='utf-8');self.write_manifest()   # main() names each source through the manifest
        producer=self.d/'producer';producer.mkdir();(producer/'SHA256SUMS').write_bytes(b'producer pins\n');(producer/'stage_major_engine.py').write_bytes(b'# stand-in for the engine module\n')
        uni.__file__=str(producer/'unified.py')   # main() checks where unified and acoustic were imported from
        self.env_seen=[];self.events=[]   # the thread variables in effect when the pools are loaded and when the engine is first used, in order
        run=types.SimpleNamespace(tracks=self.tracks,plan='p'*64,git={'head':'h'*40},root=self.d)
        def run_class(*a):self.env_seen.append({k:os.environ.get(k) for k in g.THREAD_KEYS});self.events.append('run');return run
        def load_pools():self.events.append(('load_pools',{k:os.environ.get(k) for k in g.THREAD_KEYS}))   # this interpreter may lack numpy: main()'s call is what is tested
        def launch(phase,env):
            d=self.d/('phase-'+phase);d.mkdir();(d/'manager-launch.json').write_text(json.dumps({'command':['systemd-run',*('--setenv='+k+'='+v for k,v in env.items())]}),encoding='utf-8');return d
        self.launch=launch;launch('cpu',THREADS)   # the fake run's one launch record, as the supervisor writes it
        env_before=os.environ.copy()
        def restore_env():os.environ.clear();os.environ.update(env_before)
        self.addCleanup(restore_env)
        pools=mock.patch.object(g,'pools',return_value=[('openblas',1)]);pools.start();self.addCleanup(pools.stop)   # this interpreter's own pools are not what main() verifies in a test
        loader=mock.patch.object(g,'load_pools',side_effect=load_pools);loader.start();self.addCleanup(loader.stop)
        def mod(name,**attrs):
            m=types.ModuleType(name);m.__dict__.update(attrs);return m
        engine=mod('stage_major_engine',Run=run_class,__file__=str(producer/'stage_major_engine.py'),serving=self.eng.serving)
        kr=mod('runtime',APPROVED_REFERENCE_DIGESTS=[],load=lambda:None);kc=types.ModuleType('knowledge_consumption');kc.runtime=kr
        fake={'unified':uni,'acoustic':mod('acoustic',__file__=str(producer/'acoustic.py')),'language_profile':mod('language_profile',load=lambda path:{'asr_backends':['whisper'],'knowledge':False}),
              'shared_pipeline.stage_major_engine':engine,'knowledge_consumption':kc,'knowledge_consumption.runtime':kr}
        pkg=types.ModuleType('shared_pipeline');pkg.stage_major_engine=engine;fake['shared_pipeline']=pkg
        before={k:sys.modules.get(k) for k in fake};sys.modules.update(fake)
        def restore():
            for k,v in before.items():
                if v is None:sys.modules.pop(k,None)
                else:sys.modules[k]=v
        self.addCleanup(restore);self.addCleanup(os.umask,os.umask(0o077))
        self.profile=self.d/'profile.json';self.profile.write_bytes(b'{"stand-in": "language profile"}')
        self.out=self.d/'out';report=self.d/'run-report.json';report.write_text(json.dumps({'root':str(self.d)}),encoding='utf-8');config=self.d/'config.json';config.write_bytes(b'{}')
        self.report_sha=g.sha(report)
        self.argv=['engine_gpu_differential.py','--run-report',str(report),'--report-sha256',self.report_sha,'--config',str(config),'--config-sha256','c'*64,'--fixtures',str(self.fx),'--out',str(self.out),
                   '--producer',str(producer),'--gpu-root',str(self.d/'gpu'),'--omni-root',str(self.d/'omni'),'--profile',str(self.profile),'--profile-sha256',g.sha(self.profile)]
    def call(self,check=False):
        out,err=io.StringIO(),io.StringIO();argv=sys.argv;sys.argv=self.argv
        try:
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):code=g.main()
        finally:sys.argv=argv
        if check:return code,json.loads(out.getvalue()),err.getvalue()   # no report is written
        return code,json.loads(out.getvalue()),json.loads((self.out/'report.json').read_text()),err.getvalue()
    def call_check_only(self):return self.call(check=True)
    def renew_out(self):   # main() requires a fresh private output directory: a second call in one test gets its own
        self.out=self.d/('out-'+str(time.time_ns()));self.argv[self.argv.index('--out')+1]=str(self.out)
    def test_main_identical_over_all_tracks(self):
        code,printed,report,err=self.call()
        self.assertEqual((code,report['status'],report['error']),(0,'ENGINE_GPU_DIFFERENTIAL_IDENTICAL',None));self.assertEqual(err,'')
        self.assertEqual((printed['status'],printed['tracks']),('ENGINE_GPU_DIFFERENTIAL_IDENTICAL',2))
        self.assertEqual(printed['sha256'],g.sha(self.out/'report.json'));self.assertEqual(report['acceptedClaims'],0)
        self.assertEqual(report['pins']['harness_sha256'],g.sha(g.__file__));self.assertEqual(report['pins']['run_report_sha256'],self.report_sha);self.assertFalse(report['knowledge_enabled'])
        self.assertEqual(report['thread_environment'],{'adopted':THREADS,'phases':['phase-cpu'],'pools':[['openblas',1]]});self.assertEqual(self.env_seen,[THREADS]);self.assertEqual(self.events,[('load_pools',THREADS),'run'])   # adopted, pools loaded under them, then the engine
        for sid in ('synthetic-a','synthetic-b'):   # one private work root per track, holding the two ledgers
            w=self.out/sid;self.assertTrue(w.is_dir() and w.stat().st_mode&0o077==0,w);self.assertEqual(sorted(p.name for p in w.iterdir() if p.suffix=='.sqlite'),['original.sqlite','served.sqlite'])
    def test_main_check_only_stops_before_the_first_track(self):
        self.argv.append('--check-only');self.argv[self.argv.index('--out')+1]=str(self.d/'out')   # --out stays required; check-only creates nothing
        code,printed,err=self.call_check_only()
        self.assertEqual((code,printed['status'],err),(0,'ENGINE_GPU_DIFFERENTIAL_CHECK_ONLY',''))
        self.assertEqual((printed['thread_environment'],printed['plan_identity'],printed['acceptedClaims']),({'adopted':THREADS,'phases':['phase-cpu'],'pools':[['openblas',1]]},'i'*64,0))
        self.assertEqual((self.events,self.uni.calls,self.out.exists()),([('load_pools',THREADS),'run'],0,False))
        # The refusals before the loop are the same in check-only.
        shutil.rmtree(self.d/'phase-cpu')
        with self.assertRaisesRegex(ValueError,'keeps no child launch record'):self.call_check_only()
        self.assertEqual(self.out.exists(),False)
    def test_main_refuses_a_run_it_cannot_bind_to_the_run_s_thread_environment(self):
        # No launch record: the first track never starts and nothing of either engine runs.
        shutil.rmtree(self.d/'phase-cpu')
        with self.assertRaisesRegex(ValueError,'keeps no child launch record'):self.call()
        self.assertEqual((self.env_seen,self.uni.calls,[p.name for p in self.out.iterdir()]),([],0,[]))
        # A run whose phases were launched with different counts is not one environment.
        self.launch('cpu',THREADS);self.launch('omni',THREADS|{'OMP_NUM_THREADS':'2'});self.renew_out()
        with self.assertRaisesRegex(ValueError,'different thread variables'):self.call()
        self.assertEqual(self.uni.calls,0)
    def test_main_refuses_when_its_own_pools_do_not_follow_the_run(self):
        # The first run's condition: the host's default count is still in force after the Producer import.
        self.launch('omni',THREADS)
        with mock.patch.object(g,'pools',return_value=[('openblas',16)]),self.assertRaisesRegex(ValueError,'do not follow the run'):self.call()
        self.assertEqual((self.uni.calls,[p.name for p in self.out.iterdir()]),(0,[]))
        self.renew_out()
        with mock.patch.object(g,'pools',return_value=None),self.assertRaisesRegex(ValueError,'threadpoolctl is required'):self.call()
        self.assertEqual((self.uni.calls,[p.name for p in self.out.iterdir()]),(0,[]))
    def test_main_refuses_a_report_whose_bytes_are_not_the_pinned_ones(self):
        self.argv[self.argv.index('--report-sha256')+1]='0'*64
        with self.assertRaisesRegex(ValueError,'run report pin'):self.call()
        self.assertEqual(self.env_seen,[])
    def test_main_reports_a_mismatch_and_stops_at_the_first_track(self):
        self.eng.serve_equal=False
        code,printed,report,err=self.call()
        self.assertEqual((code,report['status'],report['error'],len(report['tracks'])),(3,'ENGINE_GPU_DIFFERENTIAL_MISMATCH',None,1))
        self.assertEqual(report['tracks'][0]['difference'],{'tables':['stage']});self.assertFalse((self.out/'synthetic-b').exists())
    def test_main_names_each_source_through_the_manifest(self):
        # An admitted source keeps its container suffix: the manifest names the file, no pattern does.
        (self.fx/'synthetic-b.wav').rename(self.fx/'admitted-01.mp3')
        self.tracks.clear();self.tracks[hashlib.sha256((self.fx/'admitted-01.mp3').read_bytes()).hexdigest()]={'id':'admitted-01'}
        self.files=[{'id':'admitted-01','file':'admitted-01.mp3'}];self.write_manifest()
        code,printed,report,err=self.call()
        self.assertEqual((code,report['status'],err),(0,'ENGINE_GPU_DIFFERENTIAL_IDENTICAL',''));self.assertEqual([p.name for p in self.out.iterdir() if p.is_dir()],['admitted-01'])
        # Bytes that differ from the run are refused under the manifest's name too.
        (self.fx/'admitted-01.mp3').write_bytes(b'other bytes');self.renew_out()
        code,printed,report,err=self.call()
        self.assertEqual((code,report['status'],len(report['tracks'])),(2,'ENGINE_GPU_DIFFERENTIAL_FAILED',0));self.assertIn('source bytes differ from the run: admitted-01',report['error'])
        # A run track the manifest does not name is refused before any engine runs.
        before=self.uni.calls;self.tracks['f'*64]={'id':'admitted-00'};self.renew_out()   # sorts first: nothing of the engines has run when it is refused
        code,printed,report,err=self.call()
        self.assertEqual((code,report['status'],self.uni.calls-before,len(report['tracks'])),(2,'ENGINE_GPU_DIFFERENTIAL_FAILED',0,0));self.assertIn('KeyError',report['error'])
    def test_main_refuses_fixture_bytes_that_differ_from_the_run(self):
        (self.fx/'synthetic-b.wav').write_bytes(b'other bytes')
        code,printed,report,err=self.call()
        self.assertEqual((code,report['status'],len(report['tracks'])),(2,'ENGINE_GPU_DIFFERENTIAL_FAILED',1))
        self.assertIn('source bytes differ from the run: synthetic-b',report['error']);self.assertIn('ValueError',err)
if __name__=='__main__':unittest.main()
