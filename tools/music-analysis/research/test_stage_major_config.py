"""Offline tests of the exact runtime config generator: a throwaway Git
worktree, a fake candidate Runtime manifest and fake model files. All hashing,
Git blob binding, receipt rehash and plan derivation under test are real."""
import importlib.util,json,os,pathlib,shutil,subprocess,sys,tempfile,types,unittest
from unittest.mock import patch
P=pathlib.Path
REPO=P(__file__).resolve().parents[3];RESEARCH=REPO/'tools/music-analysis/research'
import stage_major_config as sc
from stage_major import PHASES,digest,sha
from stage_major_cpu import write
LIMITS={n:{'memory_max':2**31,'memory_swap_max':0,'tasks_max':64,'runtime_max_us':600000000} for n,_,_ in PHASES}
def ignore(_,names):return [n for n in names if n=='__pycache__']
def copy_lf(src,dst):
    """Fixture copy with CRLF checkouts normalized to Git LF bytes (a V100 checkout is LF)."""
    data=pathlib.Path(src).read_bytes().replace(bytes([13,10]),bytes([10]));pathlib.Path(dst).write_bytes(data);shutil.copymode(src,dst)
def fake_exec(path,text):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text);path.chmod(0o755)
class FakeRuntime:
    last=None
    def __init__(self,pipeline_dir,pins):
        self.pipeline_dir=P(pipeline_dir);self.pins=pins;self.identity='7'*64
        self.manifest={'candidate_code':'c'*64,'python':{'version':'.'.join(map(str,sys.version_info[:3]))},'packages':{k:{'version':'1.%d'%i} for i,k in enumerate(('numpy','scipy','librosa','soundfile','numba','llvmlite'))}}
        FakeRuntime.last=self
    def verify(self):self.verified=True
class Test(unittest.TestCase):
    def setUp(self):
        self.saved_modules={k:sys.modules.pop(k) for k in list(sys.modules) if k=='language_profile' or k.startswith('shared_pipeline')};self.saved_path=list(sys.path);self.saved_env=dict(os.environ)
        self.addCleanup(self.restore)
        self.coordinate_fixture={'format':'demucs-coordinate-runtime/1','packages':{'fixture':'CONTROLLED_NOT_MODEL_ENV'}}
        self.coordinate_mock=patch.object(sc,'coordinate_env',return_value=self.coordinate_fixture);self.coordinate_mock.start();self.addCleanup(self.coordinate_mock.stop)
        self.base=P(tempfile.mkdtemp());self.addCleanup(shutil.rmtree,self.base,ignore_errors=True)
        wt=self.base/'wt';(wt/'tools/music-analysis').mkdir(parents=True);shutil.copytree(RESEARCH,wt/'tools/music-analysis/research',ignore=ignore,copy_function=copy_lf)
        shutil.copytree(REPO/'pipelines/music-analysis',wt/'pipelines/music-analysis',ignore=ignore,copy_function=copy_lf)
        shutil.copytree(wt/'pipelines/music-analysis',self.base/'q/producer')
        fake_exec(self.base/'bin/ffmpeg','#!/bin/sh\necho fake\n');fake_exec(self.base/'bin/ffprobe','#!/bin/sh\necho fake\n');os.environ['PATH']=str(self.base/'bin')+os.pathsep+os.environ['PATH']
        omni=self.base/'gpu/omni';dw=self.base/'gpu/dw'
        (omni/'cache').mkdir(parents=True);(omni/'asset-cards').mkdir();(dw/'models').mkdir(parents=True)
        for p in (omni/'cache/m.pt',omni/'cache/tok.model',dw/'models/955717e8-8726e21a.th',dw/'models/large-v3.pt'):p.write_bytes((b'\1'+p.name.encode())*1000)
        (omni/'omni-receipt.json').write_text(json.dumps({'model_card':'omniASR_CTC_1B_v2','device':'cuda','dtype':'float16','packages':{},'files':[{'path':n,'sha256':sha(omni/'cache'/n)} for n in ('m.pt','tok.model')]}))
        (omni/'asset-cards/local.yaml').write_text('card');(dw/'gpu_pipeline.py').write_text('verifier')
        (dw/'model-receipt.json').write_text(json.dumps({'packages':{},'demucs_sha256':sha(dw/'models/955717e8-8726e21a.th'),'whisper_sha256':sha(dw/'models/large-v3.pt')}))
        for k in sc.LOCK_ROLES:(self.base/'locks').mkdir(exist_ok=True);(self.base/'locks'/(k+'.lock')).write_bytes(b'')
        git=lambda *a:subprocess.run(['git','-C',str(wt),*a],check=True,capture_output=True,text=True,env=os.environ|{'GIT_AUTHOR_NAME':'t','GIT_AUTHOR_EMAIL':'t@t','GIT_COMMITTER_NAME':'t','GIT_COMMITTER_EMAIL':'t@t'}).stdout.strip()
        git('init','-q');git('add','-A');git('commit','-q','-m','fixture');self.wt=wt;self.git=git
        self.head=git('rev-parse','HEAD');self.tree=git('rev-parse','HEAD^{tree}')
        self.spec={'format':'stage-major-spec/1','producer':str(self.base/'q/producer'),'candidate':str(wt/'pipelines/music-analysis'),'profile':str(self.base/'q/producer/profiles/my.json'),'ffmpeg':str(self.base/'bin/ffmpeg'),'ffprobe':str(self.base/'bin/ffprobe'),
                   'cpu':{'python':sys.executable},'gpu':{'omni':{'python':sys.executable,'root':str(omni)},'demucs_whisper':{'python':sys.executable,'root':str(dw)}},'locks':{k:str(self.base/'locks'/(k+'.lock')) for k in sc.LOCK_ROLES},'limits':LIMITS,'day':None}
        pkg=types.ModuleType('shared_pipeline');pkg.__path__=[];mod=types.ModuleType('shared_pipeline.runtime');mod.__file__=str(wt/'pipelines/music-analysis/shared_pipeline/runtime.py');mod.Runtime=FakeRuntime
        con=types.ModuleType('shared_pipeline.contracts');spec=importlib.util.spec_from_file_location('real_contracts',wt/'pipelines/music-analysis/shared_pipeline/contracts.py');real=importlib.util.module_from_spec(spec);spec.loader.exec_module(real);con.DURATION_PROFILES=real.DURATION_PROFILES   # the real table; only the runtime manifest is faked
        sys.modules['shared_pipeline']=pkg;sys.modules['shared_pipeline.runtime']=mod;sys.modules['shared_pipeline.contracts']=con
    def restore(self):
        sys.path[:]=self.saved_path;os.environ.clear();os.environ.update(self.saved_env)
        for k in list(sys.modules):
            if k=='language_profile' or k.startswith('shared_pipeline'):del sys.modules[k]
        sys.modules.update(self.saved_modules)
    def build(self,**kw):return sc.build(self.spec,kw.get('head',self.head),kw.get('tree',self.tree),worktree=self.wt,generator=self.wt/'tools/music-analysis/research/stage_major_config.py')
    def test_config_real_hashes_and_plan(self):
        cfg=self.build();research=self.wt/'tools/music-analysis/research';producer=self.base/'q/producer'
        self.assertEqual(cfg['format'],'stage-major-runtime/1');self.assertEqual(cfg['git']['head'],self.head);self.assertEqual(cfg['git']['tree'],self.tree)
        self.assertEqual(cfg['scripts'],{n:sha(research/n) for n in sc.SCRIPTS});self.assertEqual(cfg['producer_files']['workers.py'],sha(producer/'workers.py'));self.assertEqual(len(cfg['producer_files']),len((producer/'SHA256SUMS').read_text().splitlines()))
        self.assertEqual((cfg['cpu_runtime'],cfg['candidate_code']),('7'*64,'c'*64));self.assertEqual(cfg['limits'],LIMITS);self.assertIsNone(cfg['day']);self.assertEqual(cfg['arms'],['stage-major','original-isolated'])
        self.assertEqual(FakeRuntime.last.pins,{'producer_sha256sums':sha(producer/'SHA256SUMS'),'ffmpeg_sha256':sha(self.base/'bin/ffmpeg'),'ffprobe_sha256':sha(self.base/'bin/ffprobe')})
        self.assertTrue(FakeRuntime.last.verified)
        self.assertEqual(cfg['gpu']['demucs_whisper']['coordinate_runtime'],self.coordinate_fixture)
        self.assertNotIn('coordinate_runtime',cfg['gpu']['omni'])
        for name in ('omni','demucs_whisper'):
            env=cfg['gpu'][name]
            for rel,info in env['models'].items():self.assertEqual((sha(P(env['root'])/rel),info['bytes']),(info['sha256'],(P(env['root'])/rel).stat().st_size))
            self.assertEqual(env['python_sha256'],sha(sys.executable))
        self.assertEqual(cfg['gpu']['omni']['files'],{'omni-receipt.json':sha(self.base/'gpu/omni/omni-receipt.json'),'asset-cards/local.yaml':sha(self.base/'gpu/omni/asset-cards/local.yaml')})
        out=self.base/'config.json';write(out,cfg);csha=sha(out);manifest=self.base/'manifest.json';write(manifest,{'format':'stage-major-synthetic-fixtures/1','synthetic_only':True,'files':[{'id':'synthetic-a','sha256':'a'*64,'seconds':4,'bytes':705644},{'id':'synthetic-b','sha256':'b'*64,'seconds':96,'bytes':16934444}]})
        plan=sc.make_plan(out,csha,manifest)
        self.assertEqual(set(plan),{'format','profile_sha256','source_manifest_sha256','phase_runtime','tracks','duration'});self.assertEqual(plan['phase_runtime'],{n:digest({'config':csha,'phase':n}) for n,_,_ in PHASES})
        self.assertEqual((plan['format'],plan['duration']),('stage-major-synthetic/2',{'profile':'standard-120','max_seconds':120,'max_bytes':64*1024**2}))
        manifest2=self.base/'manifest-360.json';write(manifest2,{'format':'stage-major-synthetic-fixtures/1','synthetic_only':True,'files':[{'id':'synthetic-a','sha256':'a'*64,'seconds':4,'bytes':705644},{'id':'synthetic-b','sha256':'b'*64,'seconds':360,'bytes':16934444}]})
        with self.assertRaisesRegex(ValueError,'duration profile'):sc.make_plan(out,csha,manifest2)
        self.spec['duration_profile']='long-360';cfg=self.build();self.assertEqual(cfg['duration'],{'profile':'long-360','max_seconds':360,'max_bytes':192*1024**2});out2=self.base/'config-long.json';write(out2,cfg);lsha=sha(out2)
        self.assertEqual(sc.make_plan(out2,lsha,manifest2)['duration']['max_seconds'],360)
        self.spec['duration_profile']='long-999';self.refuse('duration profile')
        self.assertEqual(plan['source_manifest_sha256'],sha(manifest));self.assertNotEqual(sc.make_plan(out,csha,manifest)['phase_runtime']['cpu'],digest({'config':'0'*64,'phase':'cpu'}))
        with self.assertRaises(ValueError):sc.make_plan(out,'0'*64,manifest)
    def refuse(self,fragment,**kw):
        with self.assertRaisesRegex(ValueError,fragment):self.build(**kw)
    def test_wrong_head_or_tree(self):
        self.refuse('Git HEAD/TREE',head='0'*40);self.refuse('expected Git identity',head='x')
    def test_modified_worktree(self):
        (self.wt/'tools/music-analysis/research/stage_major_compare.py').write_bytes(b'# edited\n');self.refuse('tracked modifications')
    def test_model_drift(self):
        p=self.base/'gpu/dw/models/large-v3.pt';p.write_bytes(b'\2'*1000);self.refuse('model bytes drift: models/large-v3.pt')
    def test_producer_pin_drift(self):
        (self.base/'q/producer/features.py').write_text('# drifted\n');self.refuse('producer pin: features.py')
    def test_candidate_copy_is_not_the_qualified_producer(self):
        (self.wt/'pipelines/music-analysis/README.md').write_text('other producer\n');self.git('commit','-qam','other');self.head=self.git('rev-parse','HEAD');self.tree=self.git('rev-parse','HEAD^{tree}')
        self.refuse('candidate producer copy: README.md')
    def test_package_and_receipt_binding(self):
        (self.base/'gpu/dw/model-receipt.json').write_text(json.dumps({'packages':{'audio-kg-no-such-distribution':'1.0'},'demucs_sha256':sha(self.base/'gpu/dw/models/955717e8-8726e21a.th'),'whisper_sha256':sha(self.base/'gpu/dw/models/large-v3.pt')}))
        self.refuse('package metadata query failed: demucs_whisper')
    def test_spec_and_lock_guards(self):
        self.spec['limits']['omni']|={'tasks_max':0};self.refuse('spec limits: omni');self.spec['limits']['omni']['tasks_max']=64
        self.spec['profile']=str(self.base/'q/producer/README.md');self.refuse('profile must be a pinned producer file');self.spec['profile']=str(self.base/'q/producer/profiles/my.json')
        (self.base/'locks/mt_batch.lock').unlink();self.refuse('lock files must already exist');self.assertFalse((self.base/'locks/mt_batch.lock').exists())
        self.spec['locks'].pop('akg_manual');self.refuse('spec locks')
    def test_wrong_interpreter_or_decoder_path(self):
        self.spec['cpu']['python']=str(self.base/'bin/python');self.refuse('qualified CPU interpreter');self.spec['cpu']['python']=sys.executable
        os.environ['PATH']=os.pathsep.join(p for p in os.environ['PATH'].split(os.pathsep) if p!=str(self.base/'bin'));self.refuse('decoder PATH')
if __name__=='__main__':unittest.main()
