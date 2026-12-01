import pathlib,tempfile,unittest,wave,shutil
from stage_major import artifact,sha,read_json
from stage_major_child import baseline_gpu,baseline_cpu
P=pathlib.Path
H='a'*64
class Test(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=P(t.name);self.work=self.root/'work';self.work.mkdir(mode=0o700)
    def inputs(self,role,sr,ch):
        out={}
        for i,sid in enumerate(('synthetic-a','synthetic-b')):
            p=self.root/(sid+'.wav')
            with wave.open(str(p),'wb') as w:w.setparams((ch,2,sr,sr,'NONE',''));w.writeframes(bytes([i+1,0])*sr*ch)
            out[sid]={role:artifact(p,role,self.root)}
        return out
    def test_original_separate_per_track(self):
        inputs=self.inputs('separation_input',44100,2);calls=[]
        def invoke(args):
            calls.append(args);p=P(args[4]);d=P(args[5])/'955717e8'/p.stem;d.mkdir(parents=True)
            for k in ('bass','drums','other','vocals'):shutil.copyfile(p,d/(k+'.wav'))
        z=baseline_gpu(self.root,self.work,inputs,'demucs',self.root,self.root,P('/python'),'my',H,invoke)
        self.assertEqual(len(calls),2);self.assertEqual([a[2] for a in calls],['separate','separate'])
        self.assertEqual(set(z['outputs']['synthetic-b']),{'bass','drums','other','vocals'})
    def test_original_asr_canonicalization(self):
        inputs=self.inputs('vocal16',16000,1);calls=[]
        def invoke(args):
            calls.append(args);P(args[5]).write_text('{ "text" : "fixture" }')
        z=baseline_gpu(self.root,self.work,inputs,'whisper',self.root,self.root,P('/python'),'my',H,invoke)
        self.assertEqual(len(calls),2);self.assertEqual(P(z['outputs']['synthetic-a']['asr_whisper_raw']).read_text(),'{"text":"fixture"}')
    def test_original_cpu_calls(self):
        inputs=self.inputs('source',44100,2);calls=[]
        class Features:
            def basic(self,p):calls.append('basic');return {'source_audio':{'duration_s':1}}
            def harmonic_structure(self,p):calls.append('harmony');return {'fixture':'harmony'}
            def production(self,p):calls.append('production');return {'fixture':'production'}
        class KR:
            class observation:
                @staticmethod
                def validate_cross(*a):pass
            @staticmethod
            def validate_observation(*a,**kw):pass
        z=baseline_cpu(self.root,self.work,inputs,{},Features(),KR(),H)
        self.assertEqual(calls,['basic','harmony','production']*2)
        self.assertEqual(len(z['outputs']),2)
if __name__=='__main__':unittest.main()
