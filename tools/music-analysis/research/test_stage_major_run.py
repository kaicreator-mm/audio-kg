import contextlib,argparse,json,pathlib,tempfile,unittest,unittest.mock,wave,sqlite3,sys   # unittest.mock: this module uses it itself, whichever module ran before
import stage_major,stage_major_run,stage_major_supervisor
from stage_major import PHASES,WAV,sha,canonical,read_json,artifact,digest
from stage_major_cpu import write
from stage_major_host import Locks,Busy,conflicts
P=pathlib.Path
H='a'*64
LIMITS={n:{'memory_max':2**31,'memory_swap_max':0,'tasks_max':64,'runtime_max_us':180000000} for n,_,_ in PHASES}
class FakeHost:
    """Systemd replaced by an in-process fake child. Request, boundary accept,
    artifact hashing and the coordinator all stay real."""
    def __init__(self):self.calls=[];self.exit=0
    def supervise(self,req,work,python,command,env,gpu=False,tree=None,runner=None):
        r=read_json(req);name=r['phase'];_,outputs=next((n,o) for p,n,o in PHASES if p==name);root=P(command[command.index('--root')+1])
        self.calls.append({'phase':name,'python':str(command[0]),'env':env,'limits':r['limits'],'arm':r['arm'],'config':r['config_sha256'],'request':r})
        out={}
        for sid in r['inputs']:
            d=work/('fake-'+sid);d.mkdir();out[sid]={}
            for role in outputs:
                p=d/(role+('.wav' if role in WAV else '.json'))
                if role in WAV:
                    sr,ch=WAV[role]
                    with wave.open(str(p),'wb') as w:w.setparams((ch,2,sr,sr,'NONE',''));w.writeframes(bytes(sr*ch*2))
                else:p.write_text(canonical({'fixture':role,'source':sid}))
                out[sid][role]=artifact(p,role,root)
        res=write(work/'child-result.json',{'request_sha256':sha(req),'runtime':r['runtime'],'outputs':out});i='b'*32
        write(work/'child-timing.json',{'phase':name,'verify_pre_ns':1,'phase_ns':2,'verify_post_ns':1,'wall_ns':4,'phase_timing':{'phase':name}})
        write(work/'manager-launch.json',{'unit':'akg-integrated-fake.service','launch_ns':5});write(work/'manager-start.json',{'ExecMainStartTimestampMonotonic':'100'})
        write(work/'manager-end.json',{'ExecMainExitTimestampMonotonic':'200','CPUUsageNSec':'3000'});write(work/'cgroup-start.json',{'invocation_id':i})
        write(work/'cgroup-observed.json',{'invocation_id':i,'child_wall_ns':150,'child_returncode':0,'cpu_usage_usec':9,'cpu_user_usec':6,'cpu_system_usec':3,'children_user_s':.1,'children_system_s':.2,'memory_peak':1000,'swap_peak':0,'pids_peak':3,'memory_max':r['limits']['memory_max'],'memory_swap_max':0,'tasks_max':r['limits']['tasks_max']})
        (work/'resource-samples.jsonl').write_text(json.dumps({'alive':True,'memory_current':900,'memory_peak':1000,'pids_current':3,'procs':2,'limits':{'memory_max':r['limits']['memory_max'],'memory_swap_max':0,'tasks_max':r['limits']['tasks_max']},'runtime_max':'3min','cpu_usage_usec':4,'gpu_memory_used_mib':1,'gpu_util_pct':2,'tree_bytes':10})+'\n')
        return {'request_sha256':sha(req),'result_sha256':sha(res),'invocation_id':i,'exit_code':self.exit,'result':'success' if self.exit==0 else 'exit-code','main_pid':0,'control_pid':0,'active_state':'inactive','effective_limits':r['limits'],'memory_peak':1000,'swap_peak':0}
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=P(self.t.name);self.sources={}
        for i,sid in enumerate(('synthetic-a','synthetic-b')):
            p=self.d/(sid+'.wav')
            with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes(bytes([i+1,0,0,0])*44100)
            self.sources[sid]=p
        self.plan={'format':'stage-major-synthetic/1','profile_sha256':H,'source_manifest_sha256':H,'phase_runtime':{n:H for n,_,_ in PHASES},'tracks':[{'id':sid,'sha256':sha(p)} for sid,p in self.sources.items()]}
        self.host=FakeHost();self.saved=stage_major_supervisor.supervise;stage_major_supervisor.supervise=self.host.supervise;self.addCleanup(setattr,stage_major_supervisor,'supervise',self.saved)
        self.ctx={'cfg':{'limits':LIMITS,'cpu':{'python':'/cpu/python'},'gpu':{'omni':{'python':'/gpu/omni/python'},'demucs_whisper':{'python':'/gpu/dw/python'}}},'plan':self.plan,'plan_sha':H,'config_sha':'c'*64,'config_path':P('/config.json'),'code_sha':'d'*64,'arm':'stage-major','script_dir':P('/scripts'),'tree':None,'env':{'cpu':{'CUDA_VISIBLE_DEVICES':''},'gpu':{'CUDA_VISIBLE_DEVICES':'0'}},'phases':[]}
        self.guards=[]
    def execute(self,guard=lambda n,w:None,validate=lambda *a:None):
        return stage_major.run(self.plan,self.d/'out',self.sources,{n:stage_major_run.phase_adapter(self.ctx,n) for n,_,_ in PHASES},guard,validate)
    def counts(self):
        with contextlib.closing(sqlite3.connect(self.d/'out/orchestration.sqlite')) as c:return tuple(c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('phase','completion'))
    def test_adapter_chain(self):
        z=self.execute();self.assertEqual(z['status'],'CANDIDATE_ARTIFACTS_COMPLETE');self.assertEqual(self.counts(),(7,2))
        self.assertEqual([c['phase'] for c in self.host.calls],[n for n,_,_ in PHASES]);self.assertEqual([p['phase'] for p in self.ctx['phases']],[n for n,_,_ in PHASES])
        for c in self.host.calls:
            gpu=c['phase'] in ('demucs','omni','whisper');self.assertEqual(c['env']['CUDA_VISIBLE_DEVICES'],'0' if gpu else '')
            self.assertEqual(c['python'],'/gpu/omni/python' if c['phase']=='omni' else '/gpu/dw/python' if gpu else '/cpu/python')
            self.assertEqual(c['limits'],LIMITS[c['phase']]);self.assertEqual((c['arm'],c['config']),('stage-major','c'*64))
            self.assertEqual(c['request']['runtime'],H)
        t=self.ctx['phases'][2];self.assertEqual((t['unit_wall_ns'],t['child_wall_ns'],t['cpu_usage_usec'],t['alive_samples'],t['gpu_memory_peak_mib']),(100000,150,9,1,1))
        with contextlib.closing(sqlite3.connect(self.d/'out/orchestration.sqlite')) as c:
            for (name,) in c.execute('SELECT name FROM phase'):
                receipt=json.loads(c.execute('SELECT receipt FROM phase WHERE name=?',(name,)).fetchone()[0])
                self.assertEqual(receipt['terminal'],sha(self.d/'out'/('phase-'+name)/'supervision.json'))
    def test_host_busy_stops_before_child(self):
        def guard(n,w):
            self.guards.append((n,w))
            if (n,w)==('demucs','before'):raise ValueError('HOST_BUSY demucs/before: GPU_NOT_IDLE')
        z=self.execute(guard);self.assertEqual(z['status'],'HOLD_FAILED');self.assertIn('HOST_BUSY',z['error']);self.assertEqual(self.counts(),(2,0));self.assertEqual(len(self.host.calls),2)
    def test_child_failure_blocks_completion(self):
        self.host.exit=1;z=self.execute();self.assertEqual(z['status'],'HOLD_FAILED');self.assertEqual(self.counts(),(0,0));self.assertEqual(len(self.host.calls),1)
    def test_arm_binding(self):
        self.ctx['arm']='original-isolated';self.execute();self.assertTrue(all(c['arm']=='original-isolated' for c in self.host.calls))
    def test_conflicts(self):
        clean={'gpu':[{'name':'Tesla V100-SXM2-16GB','memory_used_mib':0,'memory_total_mib':16384,'utilization_pct':0}],'compute_apps':[],'running_units':[],'mem_available_bytes':20*1024**3,'disk_free_bytes':{'/x':100*1024**3},'foreign_processes':[],'pipeline_processes':[]}
        self.assertEqual(conflicts(clean),[])
        for key,value,reason in (('gpu',[{'name':'Tesla V100-SXM2-16GB','memory_used_mib':1,'memory_total_mib':16384,'utilization_pct':0}],'GPU_NOT_IDLE'),('compute_apps',['3744, python, 13066 MiB'],'GPU_NOT_IDLE'),('running_units',['r30-distill-v3-k96.service'],'CONFLICTING_UNIT'),('running_units',['akg-integrated-stale.service'],'CONFLICTING_UNIT'),('running_units',['docker.service'],None),('foreign_processes',[[1,'/home/cc/.cache/mt-pruning/x/train.py']],'FOREIGN_PROJECT_PROCESS'),('pipeline_processes',[[2,'python /p/workers.py separate']],'OTHER_PIPELINE_PROCESS'),('mem_available_bytes',1024**3,'RAM_LOW'),('disk_free_bytes',{'/x':1024**3},'DISK_LOW'),('gpu',[],'UNEXPECTED_GPU')):
            f=conflicts(clean|{key:value});self.assertEqual(reason in f,bool(reason),(key,f))
    def test_plan_duration_is_explicit_and_bound(self):
        from stage_major import check_plan,plan_duration
        self.assertEqual(plan_duration(self.plan),{'profile':'standard-120','max_seconds':120,'max_bytes':64*1024**2})   # format /1 keeps the accepted scope
        long=self.plan|{'format':'stage-major-synthetic/2','duration':{'profile':'long-360','max_seconds':360,'max_bytes':192*1024**2}};check_plan(long);self.assertEqual(plan_duration(long)['max_seconds'],360)
        with self.assertRaisesRegex(ValueError,'duration profile'):check_plan(long|{'duration':{'profile':'long-360','max_seconds':600,'max_bytes':192*1024**2}})
        with self.assertRaisesRegex(ValueError,'duration profile'):check_plan(long|{'duration':{'profile':'long-999','max_seconds':999,'max_bytes':192*1024**2}})
        with self.assertRaisesRegex(ValueError,'plan keys'):check_plan(long|{'format':'stage-major-synthetic/1'})
        with self.assertRaisesRegex(ValueError,'plan keys'):check_plan(self.plan|{'duration':long['duration']})
        self.ctx['plan']=long;self.assertEqual(self.execute()['status'],'CANDIDATE_ARTIFACTS_COMPLETE');self.assertEqual(self.counts(),(7,2))
        self.assertTrue(all(c['request']['duration']['profile']=='long-360' for c in self.host.calls))
    @unittest.skipUnless(sys.platform.startswith('linux'),'/proc host required')
    def test_settle_rechecks_utilization_only(self):
        # Seen on V100: right after the first Demucs phase NVML still read 16 %
        # with 0 MiB and no process. Only that reading may be re-sampled.
        import stage_major_host as h
        def host(seq):
            calls=[]
            def runner(args,timeout=20):
                if args[0]=='nvidia-smi' and 'memory.total' in ' '.join(args):
                    m,u=seq[min(len(calls),len(seq)-1)];calls.append(1);return 'Tesla V100-SXM2-16GB, %d, 16384, %d\n'%(m,u)
                return ''   # no compute apps, no running units
            return runner,calls
        with unittest.mock.patch.object(h.time,'sleep',lambda s:None):
            r,c=host([(0,16),(0,4),(0,0)]);s,got=h.settled([self.d],r,procs=[])
            self.assertEqual([x['utilization_pct'] for x in got],[[16],[4],[0]]);gpu=lambda s:[f for f in conflicts(s) if f.startswith('GPU')];self.assertEqual(gpu(s),[]);self.assertEqual(len(c),3)   # the WSL test disk is too small for DISK_LOW, which is not what is under test
            r,c=host([(0,16),(0,9),(0,3),(1,0)]);s,got=h.settled([self.d],r,procs=[])
            self.assertEqual((len(got),len(c),gpu(s)),(4,4,['GPU_NOT_IDLE']))   # memory appeared: a hard fact, sampled no further
            r,c=host([(0,7)]);s,got=h.settled([self.d],r,procs=[],samples=5)
            self.assertEqual((len(got),gpu(s)),(5,['GPU_NOT_IDLE']))              # never settles within the bound: busy
            r,c=host([(0,0)]);s,got=h.settled([self.d],r,procs=[])
            self.assertEqual((len(got),gpu(s)),(1,[]))                              # already idle: a single sample
    @unittest.skipUnless(sys.platform.startswith('linux'),'/proc host required')
    def test_three_idle_readings_before_a_model_phase(self):
        # The producer waits for three idle readings before it loads a model
        # (unified.gpu_stage_guard; G1/G1b P2-3). The guard before a model phase
        # asks for the same count; every other guard asks for one.
        import stage_major_host as h
        def host(seq):
            calls=[]
            def runner(args,timeout=20):
                if args[0]=='nvidia-smi' and 'memory.total' in ' '.join(args):
                    m,u=seq[min(len(calls),len(seq)-1)];calls.append(1);return 'Tesla V100-SXM2-16GB, %d, 16384, %d\n'%(m,u)
                return ''
            return runner,calls
        with unittest.mock.patch.object(h.time,'sleep',lambda s:None):
            r_,c=host([(0,16),(0,0),(0,5),(0,0),(0,0),(0,0)]);s,got=h.settled([self.d],r_,procs=[],need=3)
            self.assertEqual(([x['utilization_pct'][0] for x in got],len(c)),([16,0,5,0,0,0],6))   # a soft reading restarts the count
            r_,c=host([(0,10),(0,0)]*3);s,got=h.settled([self.d],r_,procs=[],samples=6,need=3)
            self.assertEqual((len(got),len(c)),(6,6))                                                # never three in a row: the bound, not idle
        # The guard: the bound may end on an idle reading that is not the third in a row.
        clean={'gpu':[{'name':'Tesla V100-SXM2-16GB','memory_used_mib':0,'memory_total_mib':16384,'utilization_pct':0}],'compute_apps':[],'running_units':[],'mem_available_bytes':20*1024**3,'disk_free_bytes':{'/x':100*1024**3},'foreign_processes':[],'pipeline_processes':[]}
        reading=lambda u:{'utc':'t','memory_used_mib':[0],'utilization_pct':[u],'compute_apps':0}
        for name,when,seen,expect in (('demucs','before',[reading(10),reading(0),reading(0)],'GPU_NOT_SETTLED'),('omni','before',[reading(10),reading(0),reading(0)],'GPU_NOT_SETTLED'),('whisper','before',[reading(10)]*3+[reading(0)]*3,None),('demucs','after',[reading(10),reading(0)],None),('cpu','before',[reading(10),reading(0)],None),('stem_cpu','before',[reading(10),reading(0)],None)):
            asked=[]
            def fake(roots,need=1):asked.append(need);return clean,seen
            log=self.d/('%s-%s.jsonl'%(name,when))
            with unittest.mock.patch.object(stage_major_run,'settled',fake):
                if expect:
                    with self.assertRaisesRegex(ValueError,expect):stage_major_run.Guard(open(log,'w',encoding='utf-8'),[self.d])(name,when)
                    self.assertEqual(json.loads(log.read_text().splitlines()[-1])['conflicts'],[expect])
                else:stage_major_run.Guard(open(log,'w',encoding='utf-8'),[self.d])(name,when)
            self.assertEqual(asked,[3 if (when=='before' and name in stage_major_run.GPU_PHASES) else 1],(name,when,asked))
    @unittest.skipUnless(sys.platform.startswith('linux'),'flock')
    def test_locks_all_or_none(self):
        files={k:self.d/(k+'.lock') for k in ('shared','mt_pipeline','mt_batch','akg_manual')}
        for p in files.values():p.write_bytes(b'')
        a=Locks(files);a.acquire();b=Locks(files)
        with self.assertRaises(Busy):b.acquire()
        self.assertEqual(b.fds,{});a.release();b.acquire();b.release()
        files['mt_batch'].unlink()
        with self.assertRaises(ValueError):Locks(files).acquire()
        self.assertFalse(files['mt_batch'].exists())
    def reports(self):
        self.execute();phases=self.ctx['phases']
        tracks=[{'id':sid,'source_sha256':sha(p),'artifacts':{k:H for k in ('separation_input','bass','drums','other','vocals','vocal16','asr_omni_raw','asr_whisper_raw')},'observations':{k:H for k in ('acoustic','harmony_structure','production','separation','arrangement','vocal_pitch','asr_omni','association_omni','asr_whisper','association_whisper')}} for sid,p in self.sources.items()]
        base={'format':'stage-major-arm-report/1','measured':True,'status':'DONE','plan_sha256':H,'plan':digest(self.plan),'config_sha256':'c'*64,'wall_ns':10,'phases':phases,'tracks':tracks,'acceptedClaims':0}
        return base|{'arm':'stage-major','wall_ns':5},base|{'arm':'original-isolated','wall_ns':20}
    def test_compare(self):
        c,b=self.reports();write(self.d/'c.json',c);write(self.d/'b.json',b);write(self.d/'plan.json',self.plan)
        x=argparse.Namespace(candidate=self.d/'c.json',baseline=self.d/'b.json',plan=self.d/'plan.json',out=self.d/'cmp.json')
        self.assertEqual(stage_major_run.compare(x),0);z=read_json(self.d/'cmp.json')
        self.assertEqual((z['status'],z['ratio'],len(z['phases'])),('PAIRED_EXACT_CANDIDATE_ONLY',4,7));self.assertEqual(z['phases'][2]['baseline']['cpu_usage_usec'],9);self.assertIn('model_timing',z['measurement_scope'])
        b['tracks'][0]['observations']['acoustic']='bad';write(self.d/'b2.json',b);x.baseline=self.d/'b2.json';x.out=self.d/'cmp2.json'
        self.assertEqual(stage_major_run.compare(x),2);z=read_json(self.d/'cmp2.json');self.assertEqual((z['status'],z['role_differences']),('OUTPUT_MISMATCH',['synthetic-a:acoustic']))
        c['measured']=False;write(self.d/'c2.json',c);x.candidate=self.d/'c2.json'
        with self.assertRaises(ValueError):stage_major_run.compare(x)
    def test_stand_in_schema(self):
        sys.path.insert(0,str(P(__file__).resolve().parents[3]/'pipelines/music-analysis'))
        from knowledge_consumption import runtime as kr
        import language_profile as lp
        root=self.d/'stand';work=root/'w';root.mkdir(mode=0o700);work.mkdir(mode=0o700);src=root/'in.wav'
        with wave.open(str(src),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes((b'\x30\x75\x30\x75\x10\x8a\x10\x8a')*1323000)   # +-30000 alternating stereo, 60 s; silence would make every gain identical
        roles={'synthetic-a':{'separation_input':artifact(src,'separation_input',root)}}
        import shutil
        ff=shutil.which('ffmpeg')
        if not ff:self.skipTest('FFmpeg required')
        stage_major_run.stand_ins(root,roles,{'ffmpeg':P(ff),'cpu_pins':{'ffmpeg_sha256':sha(ff)}})
        profile=lp.load(P(__file__).resolve().parents[3]/'pipelines/music-analysis/profiles/my.json');r=roles['synthetic-a']
        self.assertEqual({s:r[s]['pcm']['frames'] for s in ('bass','drums','other','vocals')},{s:2646000 for s in ('bass','drums','other','vocals')})
        self.assertEqual(len({r[s]['sha256'] for s in ('bass','drums','other','vocals')}),4)
        for role,name in (('asr_omni_raw','asr_omni'),('asr_whisper_raw','asr_whisper')):kr.validate_observation(name,read_json(root/r[role]['path']),profile,60)
        asr=read_json(root/r['asr_omni_raw']['path'])['segments'];self.assertEqual([(s['start'],s['end']) for s in asr],[(0,20),(20,40),(40,60)]);self.assertEqual([bool(s['text']) for s in asr],[True,False,True])
        # The same stand-ins under the long profile: the first CPU-side validation on V100 stopped
        # here with 'PCM profile' because the stand-ins still used the 120 s default.
        long=root/'long';long.mkdir(mode=0o700);src2=long/'in.wav'
        with wave.open(str(src2),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes((b'\x30\x75\x30\x75\x10\x8a\x10\x8a')*3351600)   # 152 s: the pattern is two stereo frames
        roles2={'synthetic-a':{'separation_input':artifact(src2,'separation_input',long,360,192*1024**2)}}
        with self.assertRaisesRegex(ValueError,'PCM profile'):stage_major_run.stand_ins(long,roles2,{'ffmpeg':P(ff),'cpu_pins':{'ffmpeg_sha256':sha(ff)}})   # the default refuses a 152 s input
        ok=root/'long-ok';ok.mkdir(mode=0o700);src3=ok/'in.wav';src3.write_bytes(src2.read_bytes())   # the refused call left long/stand-in behind: a fresh root for the accepted one
        roles2={'synthetic-a':{'separation_input':artifact(src3,'separation_input',ok,360,192*1024**2)}}
        stage_major_run.stand_ins(ok,roles2,{'ffmpeg':P(ff),'cpu_pins':{'ffmpeg_sha256':sha(ff)}},360,192*1024**2)
        r2=roles2['synthetic-a'];self.assertEqual({s:r2[s]['pcm']['frames'] for s in ('bass','drums','other','vocals')},{s:152*44100 for s in ('bass','drums','other','vocals')})
        self.assertEqual([(s['start'],s['end']) for s in read_json(ok/r2['asr_omni_raw']['path'])['segments']],[(0,20),(20,40),(40,60),(60,80),(80,100),(100,120),(120,140),(140,152)])
if __name__=='__main__':unittest.main()
