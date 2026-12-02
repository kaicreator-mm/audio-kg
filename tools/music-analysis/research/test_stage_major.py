import contextlib,pathlib,tempfile,unittest,wave,sqlite3,shutil,json,subprocess
from stage_major import run,PHASES,WAV,sha,digest,canonical,STEMS
from stage_major_cpu import prepare
P=pathlib.Path
H='a'*64
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=P(self.t.name)
        self.sources={}
        for i,sid in enumerate(('synthetic-a','synthetic-b')):
            p=self.d/(sid+'.wav')
            with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes(bytes([i+1,0,0,0])*44100)
            self.sources[sid]=p
        self.plan={'format':'stage-major-synthetic/1','profile_sha256':H,'source_manifest_sha256':H,'phase_runtime':{n:H for n,_,_ in PHASES},'tracks':[{'id':sid,'sha256':sha(p)} for sid,p in self.sources.items()]}
        self.calls=[];self.guards=[];self.valid=[]
        self.adapters={n:self.adapter(n,o) for n,_,o in PHASES}
    def adapter(self,name,outputs):
        def cb(root,work,inputs):
            self.calls.append(name);out={}
            for sid,rs in inputs.items():
                d=work/sid;d.mkdir();out[sid]={}
                for role in outputs:
                    p=d/(role+('.wav' if role in WAV else '.json'))
                    if role in WAV:
                        sr,ch=WAV[role]
                        with wave.open(str(p),'wb') as w:w.setparams((ch,2,sr,sr,'NONE',''));w.writeframes(bytes(sr*ch*2))
                    else:p.write_text(canonical({'fixture':role,'source':sid}))
                    out[sid][role]=str(p)
            return {'runtime':H,'terminal':H,'outputs':out}
        return cb
    def guard(self,n,w):self.guards.append((n,w))
    def validate(self,root,sid,r):self.valid.append(sid)
    def execute(self):return run(self.plan,self.d/'out',self.sources,self.adapters,self.guard,self.validate)
    def counts(self):
        with contextlib.closing(sqlite3.connect(self.d/'out/orchestration.sqlite')) as c:return tuple(c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('phase','completion'))
    def test_complete(self):
        r=self.execute();self.assertEqual(r['status'],'CANDIDATE_ARTIFACTS_COMPLETE');self.assertEqual(self.calls,[n for n,_,_ in PHASES]);self.assertEqual(self.counts(),(7,2));self.assertEqual(len(self.valid),2)
    def test_failure_blocks(self):
        self.adapters['omni']=lambda *a: (_ for _ in ()).throw(ValueError('fixture failure'))
        self.assertEqual(self.execute()['status'],'HOLD_FAILED');self.assertEqual(self.counts(),(4,0));self.assertNotIn('whisper',self.calls)
    def test_wrong_runtime(self):
        cb=self.adapters['demucs'];self.adapters['demucs']=lambda *a: cb(*a)|{'runtime':'b'*64}
        self.assertEqual(self.execute()['status'],'HOLD_FAILED');self.assertEqual(self.counts(),(2,0))
    def test_artifact_drift(self):
        cb=self.adapters['demucs']
        def bad(root,work,inputs):
            p=root/inputs['synthetic-a']['separation_input']['path'];p.chmod(0o600);p.write_bytes(b'changed')
            return cb(root,work,inputs)
        self.adapters['demucs']=bad
        self.assertEqual(self.execute()['status'],'HOLD_FAILED');self.assertEqual(self.counts(),(2,0))
    def test_final_refusal(self):
        def bad(*a):raise ValueError('semantic invalid')
        self.validate=bad
        self.assertEqual(self.execute()['status'],'HOLD_FAILED');self.assertEqual(self.counts(),(7,0))
    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg required')
    def test_actual_prepare(self):
        ff=P(shutil.which('ffmpeg'));h=sha(ff)
        self.adapters['prepare']=lambda r,w,i:prepare(r,w,i,ff,h,H)
        z=self.execute();self.assertEqual(z['status'],'CANDIDATE_ARTIFACTS_COMPLETE');self.assertEqual(self.counts(),(7,2))
        with contextlib.closing(sqlite3.connect(self.d/'out/orchestration.sqlite')) as c:
            a=json.loads(c.execute("SELECT receipt FROM phase WHERE name='prepare'").fetchone()[0])
        for sid,ref in a['outputs'].items():
            p=self.d/'out'/ref['separation_input']['path']
            old=self.d/(sid+'-old.wav')
            subprocess.run([str(ff),'-nostdin','-v','error','-i',str(self.sources[sid]),'-map','0:a:0','-t','600','-ac','2','-ar','44100','-c:a','pcm_s16le',str(old)],check=True)
            self.assertEqual(sha(p),sha(old))
if __name__=='__main__':unittest.main()
