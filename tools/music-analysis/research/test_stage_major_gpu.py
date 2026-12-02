import pathlib,tempfile,unittest,wave,shutil
from stage_major import artifact,sha,read_json
from stage_major_gpu import demucs_phase,omni_phase,whisper_phase
from demucs_resident import MODEL,STEMS
P=pathlib.Path
H='a'*64
class Model:
    def __init__(self):self.calls=[]
    def transcribe(self,path,**kw):
        self.calls.append(kw)
        return {'language':'my','segments':[{'start':0.,'end':1.,'text':'fixture','avg_logprob':-1.,'no_speech_prob':.2,'compression_ratio':1.}]}
class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=P(self.tmp.name);self.work=self.root/'work';self.work.mkdir(mode=0o700)
        self.checks=0;self.loads=0
    def inputs(self,role,sr,ch):
        out={}
        for i,sid in enumerate(('synthetic-a','synthetic-b')):
            p=self.root/(sid+'.wav')
            with wave.open(str(p),'wb') as w:w.setparams((ch,2,sr,sr,'NONE',''));w.writeframes(bytes([i+1,0])*sr*ch)
            out[sid]={role:artifact(p,role,self.root)}
        return out
    def verify(self,*a):self.checks+=1
    def test_demucs(self):
        inputs=self.inputs('separation_input',44100,2);calls=[]
        def invoke(args):
            calls.append(args);dest=P(args[args.index('-o')+1])
            for p in map(P,args[-2:]):
                d=dest/MODEL/p.stem;d.mkdir(parents=True)
                for s in STEMS:shutil.copyfile(p,d/(s+'.wav'))
        acc={};r=demucs_phase(self.root,self.work,inputs,self.root,self.verify,invoke,H,acc)
        self.assertEqual(len(calls),1);self.assertEqual(self.checks,2);self.assertEqual(set(r['outputs']['synthetic-a']),set(STEMS));self.assertEqual(set(r),{'runtime','terminal','outputs'})
        self.assertEqual((acc['phase'],acc['tracks']),('demucs',['synthetic-a','synthetic-b']))
    def test_whisper(self):
        inputs=self.inputs('vocal16',16000,1);m=Model();acc={}
        def load():self.loads+=1;return m
        r=whisper_phase(self.root,self.work,inputs,'my',H,self.verify,load,acc)
        self.assertEqual(set(r),{'runtime','terminal','outputs'});self.assertEqual(acc['model_load_count'],1);self.assertEqual([x['infer_ns']>=0 for x in acc['infer_ns']],[True,True])
        self.assertEqual(self.loads,1);self.assertEqual(len(m.calls),2);self.assertEqual(self.checks,2)
        self.assertEqual(m.calls[0],{'language':'my','task':'transcribe','fp16':True,'temperature':0.,'condition_on_previous_text':False,'verbose':None,'word_timestamps':False})
        self.assertEqual(read_json(r['outputs']['synthetic-b']['asr_whisper_raw'])['model'],'whisper-large-v3')
    def test_omni(self):
        inputs=self.inputs('vocal16',16000,1);d=self.root/'asset-cards';d.mkdir();card=d/'local.yaml';card.write_text('fixture')
        model=object();seen=[]
        def load(*a):self.loads+=1;return model
        def infer(m,sf,p,dst,target,h):
            self.assertIs(m,model);self.assertEqual(sha(p),h);seen.append(p);return {'target_language':target}
        acc={};r=omni_phase(self.root,self.work,inputs,self.root,H,sha(card),'mya_Mymr',H,self.verify,load,infer,None,acc)
        self.assertEqual(set(r),{'runtime','terminal','outputs'});self.assertEqual((acc['phase'],acc['model_load_count']),('omni',1))
        self.assertEqual(len(seen),2);self.assertEqual(self.loads,1);self.assertEqual(self.checks,2)
        self.assertEqual(read_json(r['outputs']['synthetic-a']['asr_omni_raw'])['target_language'],'mya_Mymr')
    def test_drift_before_load(self):
        inputs=self.inputs('vocal16',16000,1);(self.root/'synthetic-b.wav').write_bytes(b'bad')
        with self.assertRaises(Exception):whisper_phase(self.root,self.work,inputs,'my',H,self.verify,lambda: self.fail('unexpected load'))
        self.assertEqual(self.checks,0)
if __name__=='__main__':unittest.main()
