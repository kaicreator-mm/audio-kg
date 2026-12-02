"""Opt-in stage-major engine against the unchanged default producer.
The run root is built with the real research coordinator; readback, refusals,
model binding and seam restoration need no decoder. The differential and
cross-reuse test needs FFprobe/FFmpeg and the real feature stack.
"""
import json,pathlib,shutil,sys,tempfile,types,unittest,unittest.mock,wave
P=pathlib.Path
PIPELINE=P(__file__).resolve().parent
sys.path.insert(0,str(PIPELINE));sys.path.insert(0,str(PIPELINE.parents[1]/'tools/music-analysis/research'))
import unified
from shared_pipeline import stage_major_engine as e
from stage_major import run as coordinate,PHASES,WAV,sha,digest,canonical,artifact
from stage_major_compare import readback,OBS
H='a'*64
HEAD='1'*40;TREE='2'*40
def adapter(payloads,distinct=True,seconds=None):
    """Coordinator fixture: real artifact files; payload stand-ins unless provided.
    distinct=False makes every WAV of both tracks byte-identical (silence).
    seconds: per track id, so every WAV artifact matches its source duration."""
    def make(name,outputs):
        def cb(root,work,inputs):
            out={}
            for i,(sid,_) in enumerate(inputs.items()):
                d=work/('fx-'+sid);d.mkdir();out[sid]={}
                for role in outputs:
                    p=d/(role+('.wav' if role in WAV else '.json'))
                    if role in WAV:
                        sr,ch=WAV[role];frames=int(round((seconds or {}).get(sid,1)*sr))
                        with wave.open(str(p),'wb') as w:w.setparams((ch,2,sr,sr,'NONE',''));w.writeframes((bytes([1+i,0,len(role),0]) if distinct else bytes(4))*(frames*ch//2))
                    elif role=='validated_observations':p.write_text(canonical({'status':'CANDIDATE_OBSERVATIONS_ONLY','acceptedClaims':0,'observations':{k:payloads.get((sid,k),{'fixture':k,'source':sid}) for k in OBS}}))
                    else:p.write_text(canonical(payloads.get((sid,role),{'fixture':role,'source':sid})))
                    out[sid][role]=str(p)
            return {'runtime':H,'terminal':H,'outputs':out}
        return cb
    return {n:make(n,o) for n,_,o in PHASES}
def tone(path,i=0):
    with wave.open(str(path),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes(bytes([i+1,0,0,0])*44100)
    return path
class Fixture:
    """One fake completed stage-major arm: real files and a real research ledger."""
    def __init__(self,base,payloads=None,source=None,distinct=True):
        self.root=P(base);self.root.mkdir(mode=0o700);self.sources={'synthetic-a':P(source) if source else tone(self.root/'synthetic-a.wav'),'synthetic-b':tone(self.root/'synthetic-b.wav',1)}
        def seconds_of(path):
            with wave.open(str(path),'rb') as w:return w.getnframes()/w.getframerate()
        seconds={sid:seconds_of(p) for sid,p in self.sources.items()}
        self.plan={'format':'stage-major-synthetic/1','profile_sha256':H,'source_manifest_sha256':H,'phase_runtime':{n:H for n,_,_ in PHASES},'tracks':[{'id':sid,'sha256':sha(p)} for sid,p in self.sources.items()]}
        z=coordinate(self.plan,self.root/'run',self.sources,adapter(payloads or {},distinct,seconds),lambda n,w:None,lambda *a:None)
        assert z['status']=='CANDIDATE_ARTIFACTS_COMPLETE',z;self.run=self.root/'run';self.pid=digest(self.plan)
        self.config=self.root/'config.json';self.config.write_text(canonical({'format':'stage-major-runtime/1','git':{'head':HEAD,'tree':TREE},'gpu':{'omni':{'models':{'cache/m.pt':{'sha256':'a'*64}}},'demucs_whisper':{'models':{'models/955717e8-8726e21a.th':{'sha256':'b'*64},'models/large-v3.pt':{'sha256':'c'*64}}}}}));self.csha=sha(self.config)
        self.report=self.root/'report.json';self.write_report()
    def write_report(self,**over):
        self.report.write_text(canonical({'format':'stage-major-arm-report/1','status':'DONE','arm':'stage-major','measured':True,'acceptedClaims':0,'root':str(self.run),'plan':self.pid,'config_sha256':self.csha,'git':{'head':HEAD,'tree':TREE},'tracks':readback(self.run,self.plan)}|over));return sha(self.report)
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=P(self.t.name);self.fx=Fixture(self.d/'fx')
    def load(self,**kw):return e.Run(self.fx.report,self.fx.write_report(**kw),self.fx.config,self.fx.csha)
    def test_readback_binds_real_bytes(self):
        run=self.load();self.assertEqual(run.plan,self.fx.pid);self.assertEqual(sorted(run.tracks),sorted(sha(p) for p in self.fx.sources.values()))
        a=sha(self.fx.sources['synthetic-a']);t=run.tracks[a];self.assertEqual(set(t['artifacts']),set(e.ART)|{'validated_observations'});self.assertEqual(set(t['observations']),set(OBS))
        self.assertEqual(run.content(self.fx.sources['synthetic-b'],'source'),sha(self.fx.sources['synthetic-b']))
        for role in ('separation_input','vocals','vocal16'):
            p,h=t['artifacts'][role];self.assertEqual(run.content(p,role),a)
        with self.assertRaisesRegex(ValueError,'no completed stage-major result'):run.content(self.fx.config,'source')
    def test_identical_artifact_bytes_across_tracks(self):
        # Silence-like outputs make every WAV of both tracks identical; lookup
        # then prefers the track already in progress and never fails.
        fx=Fixture(self.d/'same',distinct=False);run=e.Run(fx.report,fx.write_report(),fx.config,fx.csha);a,b=(sha(fx.sources[s]) for s in ('synthetic-a','synthetic-b'))
        p,h=run.tracks[a]['artifacts']['vocals'];self.assertEqual(run.content(p,'vocals'),a);self.assertEqual(run.content(p,'vocals',b),b)
        s=e.Serving(run);f=s.features();self.assertEqual(f.basic(fx.sources['synthetic-b']),{'fixture':'acoustic','source':'synthetic-b'})
        self.assertEqual(f.arrangement({'vocals':p}),{'fixture':'arrangement','source':'synthetic-b'});self.assertEqual(s.current,b)
    def test_refuses_drift_and_wrong_arms(self):
        for over,msg in (({'status':'HOLD_FAILED'},'completed measured'),({'arm':'original-isolated'},'completed measured'),({'measured':False},'completed measured'),({'acceptedClaims':1},'completed measured'),({'config_sha256':'0'*64},'not made with this config'),({'plan':'0'*64},'phase receipt binding'),({'git':{'head':HEAD,'tree':'3'*40}},'stage-major config'),({'root':str(self.d/'nowhere')},'stage-major root')):
            with self.assertRaisesRegex(ValueError,msg):self.load(**over)
        rsha=self.fx.write_report()
        with self.assertRaisesRegex(ValueError,'report pin'):e.Run(self.fx.report,'0'*64,self.fx.config,self.fx.csha)
        with self.assertRaisesRegex(ValueError,'not made with this config'):e.Run(self.fx.report,rsha,self.fx.config,'0'*64)
        p=self.fx.run/'synthetic-a'/'source.wav';b=bytearray(p.read_bytes());b[-1]^=1;p.chmod(0o600);p.write_bytes(b)
        with self.assertRaisesRegex(ValueError,'artifact drift'):e.Run(self.fx.report,self.fx.write_report(),self.fx.config,self.fx.csha)
    def test_seam_restored_even_on_error(self):
        run=self.load();before=(sys.modules.get('features'),unified.worker,unified.track)
        with e.serving(run):self.assertIsNot(unified.track,before[2]);self.assertEqual(sys.modules['features'].__name__,'features')
        self.assertEqual((sys.modules.get('features'),unified.worker,unified.track),before)
        with self.assertRaises(RuntimeError):
            with e.serving(run):raise RuntimeError('boom')
        self.assertEqual((sys.modules.get('features'),unified.worker,unified.track),before)
    def test_served_payloads_are_private_copies(self):
        run=self.load();a=sha(self.fx.sources['synthetic-a']);s=e.Serving(run);f=s.features()
        one=f.basic(self.fx.sources['synthetic-a']);one['fixture']='mutated'
        self.assertEqual(f.basic(self.fx.sources['synthetic-a']),{'fixture':'acoustic','source':'synthetic-a'});self.assertEqual(s.served,{a:{'acoustic'}})
        with self.assertRaisesRegex(ValueError,'no completed'):f.pitch(self.fx.sources['synthetic-a'])
        self.assertEqual(f.arrangement({'vocals':run.tracks[a]['artifacts']['vocals'][0]}),{'fixture':'arrangement','source':'synthetic-a'})
        with self.assertRaisesRegex(ValueError,'before any ASR'):f.link_text_pitch({'fixture':'asr_omni','source':'synthetic-a'},None)
        s.asr_context=a
        self.assertEqual(f.link_text_pitch({'fixture':'asr_omni','source':'synthetic-a'},None),{'fixture':'association_omni','source':'synthetic-a'})
        with self.assertRaisesRegex(ValueError,'does not match'):f.link_text_pitch({'fixture':'asr_omni','source':'synthetic-a'},None)   # each backend once
        self.assertEqual(f.link_text_pitch({'fixture':'asr_whisper','source':'synthetic-a'},None),{'fixture':'association_whisper','source':'synthetic-a'})
        self.assertEqual(sorted(s.served[a]),['acoustic','arrangement','association_omni','association_whisper'])
    def test_model_identity_binding(self):
        run=self.load();root=self.d/'models';(root/'models').mkdir(parents=True);(root/'omni').mkdir()
        (root/'models/model-receipt.json').write_text(json.dumps({'demucs_sha256':'b'*64,'whisper_sha256':'c'*64}));(root/'omni/omni-receipt.json').write_text(json.dumps({'files':[{'path':'m.pt','sha256':'a'*64}]}))
        run.check_model(root/'models','separate');run.check_model(root/'models','whisper');run.check_model(root/'omni','omni')
        (root/'models/model-receipt.json').write_text(json.dumps({'demucs_sha256':'b'*64,'whisper_sha256':'d'*64}))
        with self.assertRaisesRegex(ValueError,'model identity'):run.check_model(root/'models','whisper')
@unittest.skipUnless(shutil.which('ffprobe') and shutil.which('ffmpeg'),'FFprobe/FFmpeg required')
class Differential(unittest.TestCase):
    """Same source, two fresh ledgers: the original engine, then the stage-major
    engine serving the original's own payloads. Every row must be identical and
    each engine must then find the other's stages reusable."""
    def setUp(self):
        import numpy as np,soundfile as sf
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=P(t.name);self.src=self.d/'song.wav'
        y=.2*np.sin(2*np.pi*440*np.arange(44100*3)/44100);sf.write(self.src,np.column_stack([y,y]),44100,subtype='PCM_16')   # the coordinator's PCM profile: 44.1 kHz stereo PCM16
        self.x=types.SimpleNamespace(mode='cpu',root=self.d,date=None);self.cfg={'cpu_packages':{'numpy':'test'},'ffmpeg':'fixture'}
    def rows(self,db,table):return db.execute('SELECT * FROM '+table+' ORDER BY 1,2').fetchall()
    def test_fail_closed_without_result(self):
        run=self.load_other();src=self.d/'other.wav';tone(src,3);db=unified.open_db(self.d/'other.sqlite');self.addCleanup(db.close)
        with unittest.mock.patch('unified.guard'):
            with self.assertRaisesRegex(ValueError,'no completed stage-major result'):
                with e.serving(run):unified.track(db,'s',src,self.d,self.x,self.cfg)
        self.assertEqual(db.execute('SELECT count(*) FROM stage').fetchone()[0],0)
    def load_other(self):
        fx=Fixture(self.d/'fx-other');return e.Run(fx.report,fx.write_report(),fx.config,fx.csha)
    def test_rows_identical_and_reusable(self):
        a=unified.open_db(self.d/'a.sqlite');b=unified.open_db(self.d/'b.sqlite');self.addCleanup(a.close);self.addCleanup(b.close)
        with unittest.mock.patch('unified.guard'):h=unified.track(a,'source',self.src,self.d,self.x,self.cfg)
        payloads={('synthetic-a',n):json.loads(a.execute('SELECT payload FROM stage WHERE name=?',(n,)).fetchone()[0]) for n in ('acoustic','harmony_structure','production')}
        fx=Fixture(self.d/'fx',payloads,source=self.src);run=e.Run(fx.report,fx.write_report(),fx.config,fx.csha)
        with unittest.mock.patch('unified.guard'):
            with e.serving(run) as s:h2=unified.track(b,'source',self.src,self.d,self.x,self.cfg)
            self.assertEqual(h,h2)
            for table in ('stage','stage_binding','stage_origin','source','source_origin'):self.assertEqual(self.rows(a,table),self.rows(b,table),table)
            self.assertEqual(sorted(s.served[h]),['acoustic','harmony_structure','production'])
            prov=b.execute('SELECT engine,run_plan,stages,served FROM engine_provenance').fetchall();self.assertEqual(len(prov),1);self.assertEqual((prov[0][0],prov[0][1]),(e.ENGINE,fx.pid))
            self.assertEqual(sorted(r[0] for r in b.execute('SELECT status FROM attempt').fetchall()),['DONE']*3)   # the engine wrote all three stages itself
            # Original engine on the stage-major ledger and the other way round: only reuse.
            unified.track(a,'source',self.src,self.d,self.x,self.cfg);unified.track(b,'source',self.src,self.d,self.x,self.cfg)
        # attempt is keyed by (source, stage) and overwritten in place: three REUSED rows each.
        for db in (a,b):self.assertEqual(sorted(r[0] for r in db.execute('SELECT status FROM attempt').fetchall()),['REUSED']*3)
        for table in ('stage','stage_binding','stage_origin'):self.assertEqual(self.rows(a,table),self.rows(b,table),table)
    def test_rows_identical_with_knowledge_enabled(self):
        """The production profile enables knowledge, so the unchanged track()
        runs the method plans and the knowledge review. The engine must leave
        every one of those rows identical too; it adds no adoption path."""
        import language_profile as lp
        from knowledge_consumption import runtime as kr
        a=unified.open_db(self.d/'ka.sqlite');b=unified.open_db(self.d/'kb.sqlite');self.addCleanup(a.close);self.addCleanup(b.close)
        self.x.profile=lp.load(PIPELINE/'profiles/my.json');self.x.knowledge=kr.load();self.x.asr=[]
        with unittest.mock.patch('unified.guard'):h=unified.track(a,'source',self.src,self.d,self.x,self.cfg)
        payloads={('synthetic-a',n):json.loads(a.execute('SELECT payload FROM stage WHERE name=?',(n,)).fetchone()[0]) for n in ('acoustic','harmony_structure','production')}
        fx=Fixture(self.d/'fxk',payloads,source=self.src);run=e.Run(fx.report,fx.write_report(),fx.config,fx.csha)
        with unittest.mock.patch('unified.guard'):
            with e.serving(run):h2=unified.track(b,'source',self.src,self.d,self.x,self.cfg)
            self.assertEqual(h,h2)
            for table in ('stage','stage_binding','stage_origin','source','source_origin'):self.assertEqual(self.rows(a,table),self.rows(b,table),table)
        for db in (a,b):
            self.assertEqual(db.execute("SELECT count(*) FROM stage WHERE name='knowledge_context'").fetchone()[0],1)   # the original review ran, unmodified
            self.assertEqual(db.execute('SELECT count(*) FROM completion').fetchone()[0],0)                              # a track is not a batch completion, and nothing was admitted
        self.assertEqual(b.execute('SELECT count(*) FROM engine_provenance').fetchone()[0],1)
if __name__=='__main__':unittest.main()
