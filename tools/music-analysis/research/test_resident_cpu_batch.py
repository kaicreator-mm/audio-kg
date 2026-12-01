import json,pathlib,tempfile,unittest
from resident_cpu_batch import execute,load_plan,digest,STAGES
H='a'*64
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=pathlib.Path(self.t.name)
        self.tracks=[]
        for i in range(3):
            p=self.d/('fixture'+str(i));p.write_bytes(bytes([i+1])*20)
            self.tracks.append({'source_id':str(i),'path':str(p),'sha256':digest(p)})
        self.plan={'format':'resident-cpu-batch/1','profile_sha256':H,'candidate_code':H,'runtime_identity':H,'pins':{k:H for k in ('producer_sha256sums','ffmpeg_sha256','ffprobe_sha256')},'tracks':self.tracks}
        self.p=self.d/'plan.json';self.p.write_text(json.dumps(self.plan))
        self.calls=[];self.checks=0
    def verify(self):self.checks+=1
    def fake_run(self,root,db,t):
        self.calls.append(t['source_id'])
        return {'status':'DONE','source_id':t['source_id'],'content_sha256':t['sha256'],'code':H,'runtime':H,'context':H,'measurement':H,'stages':{k:{'identity':H,'payload_sha256':H} for k in STAGES}}
    def replay(self,db,t):
        return {'content_sha256':t['sha256'],'context':H,'measurement':H,'stages':{k:{'identity':H,'payload_sha256':H} for k in STAGES}}
    def execute(self,run=None,replay=None,verify=None):
        return execute(load_plan(self.p,digest(self.p)),digest(self.p),self.d/'out',run or self.fake_run,replay or self.replay,verify or self.verify)
    def test_serial_complete(self):
        r=self.execute();self.assertEqual(r['status'],'DONE');self.assertEqual(self.calls,['0','1','2']);self.assertEqual(self.checks,6)
        self.assertEqual(json.loads((self.d/'out/batch-receipt.json').read_text()),r)
        with self.assertRaises(ValueError):self.execute()
    def test_track_failure_stops(self):
        def run(root,db,t):
            r=self.fake_run(root,db,t)
            return r if t['source_id']=='0' else r|{'status':'FAILED'}
        r=self.execute(run=run);self.assertEqual(r['status'],'HOLD_FAILED');self.assertEqual(self.calls,['0','1']);self.assertEqual([x['pass'] for x in r['tracks']],[True,False])
    def test_replay_mismatch_stops(self):
        r=self.execute(replay=lambda db,t:self.replay(db,t)|{'measurement':'b'*64})
        self.assertEqual(r['status'],'HOLD_FAILED');self.assertEqual(self.calls,['0'])
    def test_runtime_drift(self):
        def run(root,db,t):
            r=self.fake_run(root,db,t)
            return r if t['source_id']=='0' else r|{'runtime':'b'*64}
        r=self.execute(run=run);self.assertEqual(r['status'],'HOLD_FAILED');self.assertEqual(self.calls,['0','1'])
    def test_source_drift(self):
        pathlib.Path(self.tracks[0]['path']).write_bytes(b'changed')
        self.assertEqual(self.execute()['status'],'HOLD_FAILED');self.assertEqual(self.calls,[])
    def test_verify_drift(self):
        def drift():
            self.verify()
            if self.checks>1:raise ValueError('pin drift')
        self.assertEqual(self.execute(verify=drift)['status'],'HOLD_FAILED');self.assertEqual(self.calls,['0'])
    def test_duplicate_and_wrong_pin(self):
        with self.assertRaises(ValueError):load_plan(self.p,'b'*64)
        self.plan['tracks'][1]['sha256']=self.tracks[0]['sha256'];self.p.write_text(json.dumps(self.plan))
        with self.assertRaises(ValueError):load_plan(self.p,digest(self.p))
if __name__=='__main__':unittest.main()
