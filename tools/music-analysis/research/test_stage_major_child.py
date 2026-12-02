import pathlib,tempfile,unittest,wave,shutil
from stage_major import artifact,sha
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
        inputs=self.inputs('separation_input',44100,2);calls=[];acc={}
        def invoke(args,log):
            calls.append((args,log));p=P(args[4]);d=P(args[5])/'955717e8'/p.stem;d.mkdir(parents=True)
            for k in ('bass','drums','other','vocals'):shutil.copyfile(p,d/(k+'.wav'))
            log.write_text('worker fixture output')
        z=baseline_gpu(self.root,self.work,inputs,'demucs',self.root,self.root,P('/python'),'my',H,invoke,timing=acc)
        self.assertEqual([a[2] for a,_ in calls],['separate','separate']);self.assertEqual(len(calls),2)
        self.assertEqual(set(z['outputs']['synthetic-b']),{'bass','drums','other','vocals'});self.assertEqual(set(z),{'runtime','outputs'})
        self.assertEqual((acc['model_load_count'],acc['model_load_ns'],acc['infer_ns']),(2,None,None));self.assertEqual([c['model_loads'] for c in acc['worker_calls']],[1,1])
        self.assertTrue(all(c['worker_wall_ns']>=0 for c in acc['worker_calls']));self.assertEqual((self.work/'synthetic-b/worker.log').read_text(),'worker fixture output')
        self.assertEqual({c['track'] for c in acc['worker_calls']},{'synthetic-a','synthetic-b'})
    def test_original_worker_failure_stops(self):
        inputs=self.inputs('vocal16',16000,1);calls=[]
        def invoke(args,log):
            calls.append(args);log.write_text('boom')
            if len(calls)==1:raise ValueError('original worker failed')
        with self.assertRaises(ValueError):baseline_gpu(self.root,self.work,inputs,'whisper',self.root,self.root,P('/python'),'my',H,invoke)
        self.assertEqual(len(calls),1);self.assertFalse((self.work/'synthetic-b').exists())
    def test_original_asr_canonicalization(self):
        inputs=self.inputs('vocal16',16000,1);calls=[];acc={}
        def invoke(args,log):
            calls.append(args);P(args[5]).write_text('{ "text" : "fixture" }');log.write_text('')
        z=baseline_gpu(self.root,self.work,inputs,'whisper',self.root,self.root,P('/python'),'my',H,invoke,timing=acc)
        self.assertEqual(len(calls),2);self.assertEqual([a[2] for a in calls],['whisper','whisper'])
        self.assertEqual(P(z['outputs']['synthetic-a']['asr_whisper_raw']).read_text(),'{"text":"fixture"}')
        self.assertEqual(acc['internal_split_reason'],'ORIGINAL_WORKER_PROCESS_HAS_NO_INTERNAL_TIMING');self.assertEqual(set(z),{'runtime','outputs'})
    def test_original_cpu_calls(self):
        inputs=self.inputs('source',44100,2);calls=[];acc={}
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
        z=baseline_cpu(self.root,self.work,inputs,{},Features(),KR(),H,timing=acc)
        self.assertEqual(calls,['basic','harmony','production']*2)
        self.assertEqual(len(z['outputs']),2);self.assertEqual(set(z),{'runtime','outputs'})
        for sid,ns in acc['tracks'].items():
            self.assertEqual(set(ns),{'acoustic','harmony_structure','production'})
            self.assertTrue(all(v['compute_validate_write_ns']>=v['compute_ns']>=0 for v in ns.values()))
    def test_no_accumulator_no_timing(self):
        # Without an accumulator nothing is measured and the result is unchanged.
        inputs=self.inputs('vocal16',16000,1);z=baseline_gpu(self.root,self.work,inputs,'whisper',self.root,self.root,P('/python'),'my',H,lambda a,log:P(a[5]).write_text('{}'))
        self.assertEqual(set(z),{'runtime','outputs'});self.assertFalse((self.work/'child-timing.json').exists())
if __name__=='__main__':unittest.main()
