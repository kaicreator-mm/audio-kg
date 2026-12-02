"""The R20 adapter contract: every phase helper returns exactly
{runtime, terminal, outputs}. R23 timing lives only in an accumulator. The
regression this guards really happened: a 'timing' key added to the returned
dict made the coordinator hold with 'phase receipt identity' as soon as a
helper was used directly as an adapter, and only the FFmpeg-dependent tests
could see it.
"""
import hashlib,pathlib,shutil,sqlite3,sys,tempfile,types,unittest,wave
import unittest.mock
from stage_major import artifact,canonical,sha
from stage_major_cpu import prepare,stem_cpu,finalize_phase,cpu_phase
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parents[3]/'pipelines/music-analysis'))   # the real candidate package for its digest function
H='a'*64;KEYS={'runtime','terminal','outputs'};STAGES=('acoustic','harmony_structure','production')
def pd(k):return hashlib.sha256(canonical({'p':k}).encode()).hexdigest()
class Features:
    @staticmethod
    def arrangement(stems):return {'fixture':'arrangement'}
    @staticmethod
    def pitch(path):return {'fixture':'pitch'}
class Test(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=P(t.name)
    def wav(self,directory,role,sr,ch):
        d=self.root/directory;d.mkdir(exist_ok=True);p=d/(role+'.wav')
        with wave.open(str(p),'wb') as w:w.setparams((ch,2,sr,sr,'NONE',''));w.writeframes(bytes([1,0,0,0])*sr*ch)
        return {role:artifact(p,role,self.root)}
    def work(self,name):w=self.root/name;w.mkdir(mode=0o700);return w
    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg required')
    def test_prepare_is_a_valid_adapter(self):
        ff=P(shutil.which('ffmpeg'));acc={};inputs={'synthetic-a':self.wav('synthetic-a','source',44100,2)}
        z=prepare(self.root,self.work('w1'),inputs,ff,sha(ff),H,acc)
        self.assertEqual(set(z),KEYS);self.assertEqual(set(z['outputs']['synthetic-a']),{'separation_input'});self.assertEqual((acc['phase'],len(acc['tracks'])),('prepare',1))
        self.assertEqual(set(prepare(self.root,self.work('w2'),inputs,ff,sha(ff),H)),KEYS)   # no accumulator: same contract
    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg required')
    def test_stem_cpu_keeps_contract(self):
        ff=P(shutil.which('ffmpeg'));acc={};roles={}
        for s in ('bass','drums','other','vocals'):roles.update(self.wav('stem-'+s,s,44100,2))
        z=stem_cpu(self.root,self.work('w'),{'synthetic-a':roles},ff,sha(ff),H,Features,acc)
        self.assertEqual(set(z),KEYS);self.assertEqual(set(z['outputs']['synthetic-a']),{'arrangement','vocal_pitch','vocal16'});self.assertEqual(acc['phase'],'stem_cpu')
    def test_finalize_keeps_contract(self):
        acc={}
        with unittest.mock.patch('stage_major_cpu.build_observations',return_value={'fixture':1}):
            z=finalize_phase(self.root,self.work('w'),{'synthetic-a':{'vocal16':{'path':'x'}}},{},Features,types.SimpleNamespace(),types.SimpleNamespace(),H,acc)
        self.assertEqual(set(z),KEYS);self.assertEqual(set(z['outputs']['synthetic-a']),{'validated_observations'});self.assertEqual(acc['phase'],'finalize')
    def test_cpu_phase_keeps_contract(self):
        state={'durations':[]};calls=[]
        def run_track(d,db_path,sid,src,h,profile,day,pipeline_dir=None,pins=None,duration='standard-120'):
            calls.append('run');state['h']=h;state['durations'].append(duration)
            return {'status':'DONE','runtime':'R','code':'C','content_sha256':h,'duration_profile':duration,'measurement':'M','context':'X','stages':{k:{'identity':k,'payload_sha256':pd(k),'ns':5} for k in STAGES},'counts':{},'wall_ns':9}
        def verify_replay(db_path,sid,profile,day,pipeline_dir=None,pins=None,duration='standard-120'):
            calls.append('replay');state['durations'].append(duration);return {'measurement':'M','context':'X','content_sha256':state['h'],'stages':{k:{'identity':k,'payload_sha256':pd(k)} for k in STAGES}}
        fake=types.ModuleType('shared_pipeline.candidate');fake.run_track=run_track;fake.verify_replay=verify_replay
        from shared_pipeline.contracts import digest as payload_digest
        contracts=types.ModuleType('shared_pipeline.contracts');contracts.digest=payload_digest
        pkg=types.ModuleType('shared_pipeline');pkg.__path__=[];pkg.candidate=fake
        names=('shared_pipeline','shared_pipeline.candidate','shared_pipeline.contracts');saved={k:sys.modules.get(k) for k in names}
        sys.modules.update({'shared_pipeline':pkg,'shared_pipeline.candidate':fake,'shared_pipeline.contracts':contracts})
        def restore():
            for k,v in saved.items():
                if v is None:sys.modules.pop(k,None)
                else:sys.modules[k]=v
        self.addCleanup(restore)
        a=self.wav('synthetic-a','source',44100,2)['source'];b=self.wav('synthetic-b','source',44100,2)['source'];w=self.work('w')
        def seed(work):
            con=sqlite3.connect(work/'cpu.sqlite');con.execute('CREATE TABLE stage (content_sha TEXT,name TEXT,identity TEXT,payload TEXT)')
            con.executemany('INSERT INTO stage VALUES(?,?,?,?)',[(src['sha256'],k,k,canonical({'p':k})) for src in (a,b) for k in STAGES]);con.commit();con.close()
        seed(w)
        acc={};z=cpu_phase(self.root,w,{'synthetic-a':{'source':a},'synthetic-b':{'source':b}},{},None,self.root,{},'R','C',timing=acc)
        self.assertEqual(set(z),KEYS);self.assertEqual(set(z['outputs']['synthetic-a']),set(STAGES));self.assertEqual(set(z['outputs']),{'synthetic-a','synthetic-b'});self.assertEqual(acc['phase'],'cpu');self.assertEqual(calls,['run','replay','run','replay'])
        self.assertEqual(state['durations'],['standard-120']*4)   # the explicit default profile reaches run and replay
        wl=self.work('w-long');seed(wl);acc={}
        cpu_phase(self.root,wl,{'synthetic-a':{'source':a},'synthetic-b':{'source':b}},{},None,self.root,{},'R','C',duration='long-360',timing=acc)
        self.assertEqual(state['durations'][-4:],['long-360']*4);self.assertEqual(acc['duration_profile'],'long-360')
if __name__=='__main__':unittest.main()
