import pathlib,tempfile,unittest,wave
from stage_major import artifact,sha
from stage_major_cpu import write
from stage_major_boundary import request,accept
P=pathlib.Path
H='a'*64
class Test(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=P(t.name);self.work=self.root/'phase';self.work.mkdir()
        inputs={};outputs={}
        for sid in ('synthetic-a','synthetic-b'):
            p=self.root/(sid+'.wav')
            with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes(bytes(176400))
            inputs[sid]={'source':artifact(p,'source',self.root)}
            d=self.work/sid;d.mkdir();q=d/'prepared.wav';q.write_bytes(p.read_bytes());outputs[sid]={'separation_input':artifact(q,'separation_input',self.root)}
        self.limits={'memory_max':2**31,'memory_swap_max':0,'tasks_max':64,'runtime_max_us':180000000}
        self.req=request(self.root,self.work,'prepare',inputs,H,H,self.limits,H,'stage-major',H)
        self.res=self.work/'child-result.json';write(self.res,{'request_sha256':sha(self.req),'runtime':H,'outputs':outputs})
        self.obs={'request_sha256':sha(self.req),'result_sha256':sha(self.res),'invocation_id':'b'*32,'exit_code':0,'result':'success','main_pid':0,'control_pid':0,'active_state':'inactive','effective_limits':self.limits,'memory_peak':1000,'swap_peak':0}
    def test_accept(self):
        z=accept(self.root,self.work,self.req,self.obs);self.assertEqual(z['terminal'],sha(self.work/'supervision.json'))
    def test_running_refused(self):
        with self.assertRaises(ValueError):accept(self.root,self.work,self.req,self.obs|{'main_pid':1})
    def test_limit_drift(self):
        with self.assertRaises(ValueError):accept(self.root,self.work,self.req,self.obs|{'effective_limits':self.limits|{'tasks_max':128}})
    def test_result_drift(self):
        self.res.write_text('{}')
        with self.assertRaises(ValueError):accept(self.root,self.work,self.req,self.obs)
if __name__=='__main__':unittest.main()
