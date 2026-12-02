"""Admitted real contents as stage-major sources: the private admission is
part of the exact identity, the sealed synthetic pair is unchanged, and the
original bytes are decoded only by the unchanged consumers."""
import hashlib,json,os,pathlib,shutil,sys,tempfile,unittest,wave
import stage_major_admitted as adm
from stage_major import PHASES,WAV,ADMITTED_FORMAT,artifact,check_duration,check_plan,read_json,sha,track_ids_ok,verify_roles
from stage_major_boundary import request
from stage_major_gpu import ordered
P=pathlib.Path
PRODUCER=str(P(__file__).resolve().parents[3]/'pipelines/music-analysis')
H='a'*64
LONG={'profile':'long-360','max_seconds':360,'max_bytes':192*1024**2}
LIMITS={'memory_max':2**31,'memory_swap_max':0,'tasks_max':64,'runtime_max_us':180000000}
def hx(i):return hashlib.sha256(str(i).encode()).hexdigest()
def dump(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def mp3_bytes(i):return b'ID3'+bytes([i])*1000   # arbitrary original bytes; nothing here decodes them
def receipt(expected=None,**over):
    expected=expected if expected is not None else [hx(i) for i in range(3)]
    return {'format':adm.RECEIPT,'repo':'kaicreator-mm/audio-kg','issue':226,'comment_id':'7280000000','comment_sha256':'c'*64,'expected':expected,'head':'d'*40,'tree':'e'*40,'config_sha256':'f'*64,'max_tracks':len(expected)}|over
def plan(a,ids=None):
    ids=ids or adm.admitted_ids(len(a['expected']))
    return {'format':ADMITTED_FORMAT,'profile_sha256':H,'source_manifest_sha256':'b'*64,'phase_runtime':{n:H for n,_,_ in PHASES},'tracks':[{'id':i,'sha256':hx(int(i[-2:])-1)} for i in ids],'duration':LONG,'admission':{'issue':a['issue'],'comment_id':a['comment_id'],'receipt_sha256':'9'*64}}
def source(root,p):return artifact(p,'source',root,360,192*1024**2,False)
def wav(path,seconds,rate=44100,channels=2):
    """A non-silent 16-bit PCM WAV of exactly `seconds` seconds (the pattern is not silence, so gains differ)."""
    frames=int(rate*seconds)
    with wave.open(str(path),'wb') as w:w.setparams((channels,2,rate,rate,'NONE',''));w.writeframes((b'\x30\x75\x30\x75\x10\x8a\x10\x8a'*(frames//2)) if channels==2 else (b'\x30\x75'*frames))
    return path
class Test(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=P(t.name);self.k=0
    def root(self,n=3):
        """A private root of n admitted original bytes; each one's hash is its content."""
        self.k+=1;r=self.d/('src-%d'%self.k);r.mkdir(mode=0o700);rows=[];expected=[]
        for i in range(1,n+1):
            p=r/('admitted-%02d.mp3'%i);p.write_bytes(mp3_bytes(i));p.chmod(0o600)
            rows.append({'id':'admitted-%02d'%i,'file':p.name,'sha256':sha(p),'bytes':p.stat().st_size});expected.append(sha(p))
        (r/'manifest.json').write_bytes(dump({'format':adm.FORMAT,'private':True,'admission':{'issue':226,'comment_id':'7280000000'},'files':rows}).encode())
        return r,expected,rows
    def rewrite(self,r,mutate):
        z=read_json(r/'manifest.json');mutate(z);(r/'manifest.json').write_text(dump(z),encoding='utf-8')
    def test_track_ids(self):
        self.assertTrue(track_ids_ok(['synthetic-a','synthetic-b']));self.assertTrue(track_ids_ok(['admitted-01']));self.assertTrue(track_ids_ok(['admitted-%02d'%i for i in range(1,12)]))
        for bad in ([],['admitted-00'],['admitted-1'],['admitted-01','admitted-02','admitted-01'],['admitted-02','admitted-01'],['admitted-%02d'%i for i in range(1,13)],['synthetic-a'],['synthetic-b','synthetic-a'],['synthetic-a','admitted-01'],'admitted-01',None):
            self.assertFalse(track_ids_ok(bad),bad)
    def test_admitted_plan_schema(self):
        a=receipt();check_plan(plan(a))
        bad=[lambda p:p.pop('admission'),lambda p:p['admission'].update(extra=1),lambda p:p['admission'].update(issue=True),lambda p:p['admission'].update(issue=0),lambda p:p['admission'].update(comment_id='abc'),lambda p:p['admission'].update(receipt_sha256='short'),lambda p:p.pop('duration'),lambda p:p.update(format='stage-major-synthetic/2'),lambda p:p.update(tracks=p['tracks'][:1]+[{'id':'admitted-03','sha256':p['tracks'][1]['sha256']}]),lambda p:p.update(tracks=list(reversed(p['tracks']))),lambda p:p.update(tracks=[]),lambda p:p.update(tracks=[{'id':'synthetic-a','sha256':H}]),lambda p:p.update(tracks=[{'id':'admitted-01','sha256':H,'extra':1}]),lambda p:p.update(extra=1)]
        for f in bad:
            p=plan(a);f(p)
            with self.assertRaises(ValueError):check_plan(p)
        with self.assertRaises(ValueError):check_plan(plan(a)|{'tracks':[{'id':'synthetic-a','sha256':H},{'id':'synthetic-b','sha256':H}]})   # the sealed pair stays a synthetic plan
        one=receipt([hx(0)]);check_plan(plan(one));self.assertEqual([t['id'] for t in plan(one)['tracks']],['admitted-01'])
    def test_receipt_binds_code_config_and_contents(self):
        a=receipt();adm.check_receipt(a,'f'*64,'d'*40,'e'*40)
        for over in ({'head':'0'*40},{'tree':'0'*40},{'config_sha256':'0'*64},{'max_tracks':4},{'max_tracks':0},{'max_tracks':True},{'expected':['xyz']},{'expected':[]},{'expected':[hx(0),hx(0)]},{'expected':[hx(i) for i in range(12)]},{'comment_id':'x1'},{'comment_sha256':'no'},{'issue':0},{'issue':True},{'repo':'other/repo'},{'format':'other'},{'extra':1}):
            with self.assertRaises(ValueError):adm.check_receipt(a|over,'f'*64,'d'*40,'e'*40)
        adm.check_receipt(a|{'max_tracks':2},'f'*64,'d'*40,'e'*40)   # fewer tracks than admitted contents is a narrower batch, not a wider one
    @unittest.skipIf(os.name!='posix','POSIX file modes: the private root is a POSIX fact')
    def test_source_root_verifies_against_the_admission(self):
        r,expected,rows=self.root(3);a=receipt(expected)
        m=adm.verify(r,a);self.assertEqual([x['id'] for x in m['files']],['admitted-01','admitted-02','admitted-03'])
        paths,msha=adm.load(r,a);self.assertEqual((msha,sorted(paths)),(sha(r/'manifest.json'),['admitted-01','admitted-02','admitted-03']))
        with self.assertRaisesRegex(ValueError,'track set/order'):adm.verify(r,a|{'max_tracks':2})   # more files than the admission allows
        r,expected,rows=self.root(3)
        with self.assertRaisesRegex(ValueError,'not an admitted content'):adm.verify(r,receipt(expected[:2]+[hx(99)]))
        self.rewrite(r,lambda z:z.update(files=list(reversed(z['files']))))
        with self.assertRaisesRegex(ValueError,'track set/order'):adm.verify(r,receipt(expected))
        r,expected,rows=self.root(3);(r/'notes.txt').write_text('x')
        with self.assertRaisesRegex(ValueError,'holds more than'):adm.verify(r,receipt(expected))
        r,expected,rows=self.root(3)
        with self.assertRaisesRegex(ValueError,'not this admission'):adm.verify(r,receipt(expected,comment_id='1'))
        r,expected,rows=self.root(1);(r/'admitted-01.mp3').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'source bytes'):adm.verify(r,receipt(expected))
        r,expected,rows=self.root(2);(r/'admitted-02.mp3').unlink();(r/'admitted-02.mp3').symlink_to(r/'admitted-01.mp3')
        with self.assertRaisesRegex(ValueError,'source bytes'):adm.verify(r,receipt(expected))
        r,expected,rows=self.root(1);r.chmod(0o755)
        with self.assertRaisesRegex(ValueError,'private admitted source root'):adm.verify(r,receipt(expected))
        for mutate,why in ((lambda z:z['files'][0].update(extra=1),'source rows'),(lambda z:z['files'][0].update(file='admitted-01.exe'),'source rows'),(lambda z:z['files'][0].update(file='x/admitted-01.mp3'),'source rows'),(lambda z:z['files'][0].update(bytes=1),'source bytes'),(lambda z:z['files'][0].pop('sha256'),'source rows'),(lambda z:z.update(extra=1),'admitted source manifest'),(lambda z:z.update(private=False),'admitted source manifest'),(lambda z:z.update(format='stage-major-synthetic-fixtures/1'),'admitted source manifest')):
            r,expected,rows=self.root(1);self.rewrite(r,mutate)
            with self.assertRaisesRegex(ValueError,why):adm.verify(r,receipt(expected))
    def test_original_bytes_are_a_source_without_pcm(self):
        r,expected,rows=self.root(1);p=r/'admitted-01.mp3'
        a=source(r,p);self.assertEqual(set(a),{'sha256','bytes','path'});self.assertEqual(a['sha256'],expected[0])
        with self.assertRaises(wave.Error):artifact(p,'source',r,360,192*1024**2)   # the synthetic default still demands the PCM profile
        verify_roles({'source':a},r,360,192*1024**2,False);p.chmod(0o600);p.write_bytes(p.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError,'artifact drift'):verify_roles({'source':a},r,360,192*1024**2,False)
        with self.assertRaisesRegex(ValueError,'artifact size'):artifact(p,'source',r,360,1000,False)
        q=wav(r/'sep.wav',1)   # a WAV role keeps its PCM check whatever the source kind
        self.assertEqual(artifact(q,'separation_input',r,360,192*1024**2,False)['pcm'],{'frames':44100,'rate':44100,'channels':2})
        q.write_bytes(b'RIFFxxxxWAVEjunk')
        with self.assertRaises(wave.Error):artifact(q,'separation_input',r,360,192*1024**2,False)
    def test_duration_of_admitted_tracks(self):
        sep={'pcm':{'frames':44100*100,'rate':44100}};voc={'pcm':{'frames':16000*100,'rate':16000}}
        self.assertIsNone(check_duration({'source':{}},100.0))   # nothing decoded yet
        check_duration({'source':{},'separation_input':sep,'vocal16':voc},100.0);check_duration({'source':{},'separation_input':sep},100.4)
        with self.assertRaisesRegex(ValueError,'decoded duration differs'):check_duration({'source':{},'separation_input':sep},100.6)
        for bad in (None,True,'100',0):
            with self.assertRaisesRegex(ValueError,'probed source duration'):check_duration({'source':{},'separation_input':sep},bad)
        with self.assertRaisesRegex(ValueError,'artifact duration mismatch'):check_duration({'source':{},'separation_input':sep,'vocal16':{'pcm':{'frames':16000*100+2,'rate':16000}}},100.0)
        check_duration({'source':{},'separation_input':sep,'vocal16':{'pcm':{'frames':16000*100+1,'rate':16000}}},100.0)   # one frame is the tolerance, as before
        # A PCM source keeps the reviewed one-frame rule against the source itself.
        pcmroles={'source':{'pcm':{'frames':44100*100,'rate':44100}},'separation_input':sep,'vocal16':voc}
        check_duration(pcmroles);check_duration({'source':pcmroles['source']})
        with self.assertRaisesRegex(ValueError,'artifact duration mismatch'):check_duration(pcmroles|{'separation_input':{'pcm':{'frames':44100*100+2,'rate':44100}}})
        check_duration(pcmroles|{'separation_input':{'pcm':{'frames':44100*100+1,'rate':44100}}})
    def test_request_and_gpu_inputs_take_admitted_tracks(self):
        r,expected,rows=self.root(2);w=self.d/'w';w.mkdir();b={'admitted-01':{'source':source(r,r/'admitted-01.mp3')},'admitted-02':{'source':source(r,r/'admitted-02.mp3')}}
        z=read_json(request(r,w,'cpu',b,H,H,LIMITS,H,'stage-major',H,LONG,False))
        self.assertIs(z['source_pcm'],False);self.assertEqual(list(z['inputs']),['admitted-01','admitted-02']);self.assertEqual(z['duration'],LONG)
        for name,bad in (('w2',{'admitted-02':b['admitted-02'],'admitted-01':b['admitted-01']}),('w3',{'admitted-01':b['admitted-01'],'synthetic-b':b['admitted-02']})):
            w=self.d/name;w.mkdir()
            with self.assertRaisesRegex(ValueError,'request inputs'):request(r,w,'cpu',bad,H,H,LIMITS,H,'stage-major',H,LONG,False)
        w6=self.d/'w6';w6.mkdir()
        self.assertEqual(list(read_json(request(r,w6,'cpu',{'admitted-01':b['admitted-01']},H,H,LIMITS,H,'stage-major',H,LONG,False))['inputs']),['admitted-01'])   # one admitted track is a whole batch
        # A synthetic request keeps its reviewed shape: no source kind is written.
        s=self.d/'syn';s.mkdir();sw=wav(s/'a.wav',1);sw2=wav(s/'b.wav',1);w5=self.d/'w5';w5.mkdir()
        z2=read_json(request(s,w5,'cpu',{'synthetic-a':{'source':artifact(sw,'source',s)},'synthetic-b':{'source':artifact(sw2,'source',s)}},H,H,LIMITS,H,'stage-major',H))
        self.assertNotIn('source_pcm',z2);self.assertEqual(list(z2['inputs']),['synthetic-a','synthetic-b'])
        w7=self.d/'w7';w7.mkdir()
        with self.assertRaisesRegex(ValueError,'request inputs'):request(s,w7,'cpu',{'synthetic-a':{'source':artifact(sw,'source',s)}},H,H,LIMITS,H,'stage-major',H)   # the synthetic kind is still exactly the pair
        # GPU phases take admitted tracks in order as well.
        v=self.d/'voc';v.mkdir();v1=wav(v/'admitted-01.wav',1,16000,1);v2=wav(v/'admitted-02.wav',1,16000,1)
        r16={'admitted-01':{'vocal16':artifact(v1,'vocal16',v)},'admitted-02':{'vocal16':artifact(v2,'vocal16',v)}}
        self.assertEqual([s for s,_,_ in ordered(r16,'vocal16',v)],['admitted-01','admitted-02'])
        with self.assertRaisesRegex(ValueError,'ordered tracks'):ordered({'admitted-02':r16['admitted-02'],'admitted-01':r16['admitted-01']},'vocal16',v)
        with self.assertRaisesRegex(ValueError,'ordered tracks'):ordered({'admitted-01':r16['admitted-01'],'synthetic-b':r16['admitted-02']},'vocal16',v)
    @unittest.skipIf(os.name!='posix','POSIX file modes')
    def test_admitted_plan_is_bound_to_the_receipt(self):
        from stage_major_config import make_admitted_plan,make_plan
        r,expected,rows=self.root(2)
        cfg=self.d/'config.json';cfg.write_text(dump({'format':'stage-major-runtime/1','git':{'head':'d'*40,'tree':'e'*40},'profile_sha256':H,'duration':LONG}),encoding='utf-8');csha=sha(cfg)
        a=receipt(expected,config_sha256=csha);rp=self.d/'admission.json';rp.write_text(dump(a),encoding='utf-8');rsha=sha(rp);m=r/'manifest.json'
        p=make_admitted_plan(cfg,csha,m,rp,rsha);check_plan(p)
        self.assertEqual((p['format'],[t['id'] for t in p['tracks']],p['source_manifest_sha256'],p['duration'],p['admission']),(ADMITTED_FORMAT,['admitted-01','admitted-02'],sha(m),LONG,{'issue':226,'comment_id':'7280000000','receipt_sha256':rsha}))
        self.assertEqual([t['sha256'] for t in p['tracks']],expected)
        other=self.d/'other.json';other.write_text(dump(a|{'head':'0'*40}),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'not for this code and config'):make_admitted_plan(cfg,csha,m,other,sha(other))
        with self.assertRaisesRegex(ValueError,'receipt pin'):make_admitted_plan(cfg,csha,m,rp,'0'*64)
        with self.assertRaisesRegex(ValueError,'config pin'):make_admitted_plan(cfg,'0'*64,m,rp,rsha)
        r3,expected3,rows3=self.root(3)   # a root with more sources than this admission allows
        with self.assertRaisesRegex(ValueError,'track set/order'):make_admitted_plan(cfg,csha,r3/'manifest.json',rp,rsha)
        with self.assertRaisesRegex(ValueError,'fixture manifest'):make_plan(cfg,csha,m)   # the synthetic builder refuses an admitted manifest
    def test_entry_binds_the_admission_by_both_pins(self):
        # Finding P2-1 of review #226: --admission-sha was declared and never read.
        import argparse,stage_major_run as sr
        a=receipt();rp=self.d/'admission.json';rp.write_text(dump(a),encoding='utf-8');rsha=sha(rp)
        p={'admission':{'issue':226,'comment_id':'7280000000','receipt_sha256':rsha}}
        self.assertEqual(sr.admitted_receipt(argparse.Namespace(admission=rp,admission_sha=rsha),p,'f'*64,'d'*40,'e'*40),a)
        with self.assertRaisesRegex(ValueError,'--admission and --admission-sha'):sr.admitted_receipt(argparse.Namespace(admission=None,admission_sha=rsha),p,'f'*64,'d'*40,'e'*40)
        with self.assertRaisesRegex(ValueError,'--admission and --admission-sha'):sr.admitted_receipt(argparse.Namespace(admission=rp,admission_sha=None),p,'f'*64,'d'*40,'e'*40)
        with self.assertRaisesRegex(ValueError,'file pin'):sr.admitted_receipt(argparse.Namespace(admission=rp,admission_sha='0'*64),p,'f'*64,'d'*40,'e'*40)   # the file is not what the operator said
        with self.assertRaisesRegex(ValueError,'differs from the plan pin'):sr.admitted_receipt(argparse.Namespace(admission=rp,admission_sha=rsha),p|{'admission':p['admission']|{'receipt_sha256':'0'*64}},'f'*64,'d'*40,'e'*40)   # not what the plan pins
        with self.assertRaisesRegex(ValueError,'admission identity'):sr.admitted_receipt(argparse.Namespace(admission=rp,admission_sha=rsha),p|{'admission':p['admission']|{'comment_id':'1'}},'f'*64,'d'*40,'e'*40)
        with self.assertRaisesRegex(ValueError,'not for this code and config'):sr.admitted_receipt(argparse.Namespace(admission=rp,admission_sha=rsha),p,'0'*64,'d'*40,'e'*40)
    def sealed_args(self):
        """What the entry's sealed() takes for an admitted plan: a private source root, a config that binds this
        repository's Producer as both producer and candidate, the receipt and the plan built for it."""
        import argparse,stage_major_run as sr
        from stage_major import digest
        r,expected,rows=self.root(2);psha=sha(P(PRODUCER)/'profiles/my.json')
        cfg=self.d/'config.json';cfg.write_text(dump({'format':'stage-major-runtime/1','arms':list(sr.ARMS),'git':{'head':'d'*40,'tree':'e'*40},'profile_sha256':psha,'profile':str(P(PRODUCER)/'profiles/my.json'),'producer':PRODUCER,'candidate':PRODUCER}),encoding='utf-8');csha=sha(cfg)
        a=receipt(expected,config_sha256=csha);rp=self.d/'admission.json';rp.write_text(dump(a),encoding='utf-8');rsha=sha(rp)
        p=plan(a);p.update(tracks=[{'id':t['id'],'sha256':h} for t,h in zip(p['tracks'],expected)],profile_sha256=psha,source_manifest_sha256=sha(r/'manifest.json'),phase_runtime={n:digest({'config':csha,'phase':n}) for n,_,_ in PHASES},admission={'issue':a['issue'],'comment_id':a['comment_id'],'receipt_sha256':rsha});check_plan(p)
        pp=self.d/'plan.json';pp.write_text(dump(p),encoding='utf-8')
        saved=sys.path[:];self.addCleanup(sys.path.__setitem__,slice(None),saved)   # sealed() puts the Producer first
        return argparse.Namespace(config=cfg,config_sha=csha,plan=pp,plan_sha=sha(pp),fixtures=r,admission=rp,admission_sha=rsha)
    @unittest.skipIf(os.name!='posix','POSIX file modes: the private root is a POSIX fact')
    def test_entry_sealed_loads_admitted_sources(self):
        # The first real-song sequence (audio-kg, 2026-12-02T19:47Z) stopped inside sealed(): it used the name
        # stage_major_admitted, which only admitted_receipt() imports, and imports locally. Every earlier test of
        # the entry stopped short of sealed() itself. The Producer's modules are stand-ins here, so this runs
        # wherever the file modes are POSIX; the next test does the same with the real Producer.
        import types,stage_major_run as sr
        from unittest import mock
        x=self.sealed_args();here=P(PRODUCER).resolve();research=P(sr.__file__).resolve().parent
        def module(rel,attrs=()):
            m=types.ModuleType(rel.split('/')[-1]);m.__file__=str(here/rel);m.__dict__.update(attrs);return m
        acoustic=module('acoustic.py');lp=module('language_profile.py',{'load':lambda path:{'language':'my','asr_backends':['omni','whisper']}})
        kc=types.ModuleType('knowledge_consumption');kc.__path__=[];kc.runtime=module('knowledge_consumption/runtime.py')
        fake={'features':module('features.py'),'unified':module('unified.py',{'acoustic':acoustic}),'acoustic':acoustic,'language_profile':lp,'knowledge_consumption':kc}
        with mock.patch.dict(sys.modules,fake),mock.patch.object(sr,'bind',return_value=research):
            cfg,p,sources,script_dir,profile,features,unified,kr=sr.sealed(x)
        self.assertEqual([sources[i].name for i in sorted(sources)],['admitted-01.mp3','admitted-02.mp3'])
        self.assertIs(x.source_pcm,False);self.assertTrue(callable(x.probe))
        self.assertEqual((cfg['git'],p['format'],script_dir,profile['language']),({'head':'d'*40,'tree':'e'*40},ADMITTED_FORMAT,research,'my'))
    def test_entry_sealed_with_the_real_producer(self):
        # The same call without stand-ins, where the Producer's own dependencies are installed (the qualified host).
        import stage_major_run as sr
        from unittest import mock
        try:sys.path.insert(0,PRODUCER);import features,unified,language_profile
        except ImportError as e:self.skipTest('Producer dependencies required: %s'%e)
        finally:sys.path.remove(PRODUCER)
        x=self.sealed_args()
        with mock.patch.object(sr,'bind',return_value=P(sr.__file__).resolve().parent):cfg,p,sources,script_dir,profile,features,unified,kr=sr.sealed(x)
        self.assertEqual([sources[i].name for i in sorted(sources)],['admitted-01.mp3','admitted-02.mp3']);self.assertIs(x.source_pcm,False)
        self.assertEqual(profile['asr_backends'],['omni','whisper'])
    @unittest.skipIf(os.name!='posix','POSIX file modes')
    def test_coordinator_runs_an_admitted_plan(self):
        import stage_major
        from stage_major_compare import OBS
        r,expected,rows=self.root(2);p=plan(receipt(expected));p['tracks']=[{'id':t['id'],'sha256':h} for t,h in zip(p['tracks'],expected)]
        sources={t['id']:r/rows[i]['file'] for i,t in enumerate(p['tracks'])};calls=[]
        def fake(name):
            needs,outputs=next((n,o) for ph,n,o in PHASES if ph==name)
            def adapter(root,work,inputs):
                calls.append((name,list(inputs)));result={}
                for sid in inputs:
                    d=work/sid;d.mkdir();result[sid]={}
                    for role in outputs:
                        q=d/(role+('.wav' if role in WAV else '.json'))
                        if role in WAV:wav(q,63.5,*WAV[role])
                        elif role=='validated_observations':q.write_text(json.dumps({'status':'CANDIDATE_OBSERVATIONS_ONLY','acceptedClaims':0,'observations':{k:{} for k in OBS}}))
                        else:q.write_text('{}')
                        result[sid][role]=str(q)
                return {'runtime':p['phase_runtime'][name],'terminal':H,'outputs':result}
            return adapter
        adapters={n:fake(n) for n,_,_ in PHASES};out=self.d/'run';probed=[]
        with self.assertRaisesRegex(ValueError,'duration probe'):stage_major.run(p,out,sources,adapters,lambda n,w:None,lambda *a:None)
        self.assertFalse(out.exists())
        z=stage_major.run(p,out,sources,adapters,lambda n,w:None,lambda *a:None,lambda path:(probed.append(P(path).name),63.5)[1])
        self.assertEqual(z['status'],'CANDIDATE_ARTIFACTS_COMPLETE',z.get('error'));self.assertEqual(calls,[(n,['admitted-01','admitted-02']) for n,_,_ in PHASES])
        self.assertEqual(probed,['source.mp3','source.mp3']);self.assertTrue((out/'admitted-01'/'source.mp3').is_file());self.assertFalse((out/'admitted-01'/'source.wav').exists())
        # The readback the entry writes into its report, from the ledger and the artifact bytes, for an admitted plan too.
        from stage_major_compare import readback
        tracks=readback(out,p)
        self.assertEqual([(t['id'],t['source_sha256']) for t in tracks],[('admitted-01',expected[0]),('admitted-02',expected[1])])
        self.assertEqual([sorted(t['observations']) for t in tracks],[sorted(OBS)]*2)
        self.assertEqual(tracks[0]['artifacts']['separation_input'],sha(out/'phase-prepare'/'admitted-01'/'separation_input.wav'))
        z2=stage_major.run(p,self.d/'run2',sources,adapters,lambda n,w:None,lambda *a:None,lambda path:70.0)   # a probe that disagrees with the decoded audio
        self.assertEqual(z2['status'],'HOLD_FAILED');self.assertTrue(z2['error'].startswith('ValueError: decoded duration differs from the source'),z2['error'])
        z3=stage_major.run(p,self.d/'run3',sources,adapters,lambda n,w:None,lambda *a:None,lambda path:0.4)   # below the producer's 0.5 s minimum: refused at the snapshot
        self.assertEqual(z3['status'],'HOLD_FAILED');self.assertTrue(z3['error'].startswith('ValueError: admitted source duration'),z3['error'])
    def test_stand_in_spans_follow_a_fractional_duration(self):
        ff=shutil.which('ffmpeg')
        if not ff:self.skipTest('FFmpeg required')
        import stage_major_run
        sys.path.insert(0,PRODUCER)
        from knowledge_consumption import runtime as kr
        import language_profile as lp
        profile=lp.load(P(PRODUCER)/'profiles/my.json');cfg={'ffmpeg':P(ff),'cpu_pins':{'ffmpeg_sha256':sha(ff)}}
        def track(name):
            """One admitted track in a run root: the snapshot of the original bytes and a 63.5 s decoded separation input."""
            run=self.d/name;run.mkdir(mode=0o700);(run/'admitted-01').mkdir(mode=0o700);(run/'admitted-01'/'source.mp3').write_bytes(mp3_bytes(1))
            return run,{'admitted-01':{'source':source(run,run/'admitted-01'/'source.mp3'),'separation_input':artifact(wav(run/'admitted-01'/'sep.wav',63.5),'separation_input',run,360,192*1024**2)}}
        asked=[];run,roles=track('run')
        stage_major_run.stand_ins(run,roles,cfg,360,192*1024**2,lambda path:(asked.append(P(path).name),63.5)[1])
        z=roles['admitted-01'];omni=read_json(run/z['asr_omni_raw']['path'])['segments']
        self.assertEqual(asked,['source.mp3']);self.assertEqual([(s['start'],s['end']) for s in omni],[(0,20),(20,40),(40,60),(60,63.5)])
        self.assertEqual(read_json(run/z['asr_whisper_raw']['path'])['segments'][0]['end'],10)
        for role,name in (('asr_omni_raw','asr_omni'),('asr_whisper_raw','asr_whisper')):kr.validate_observation(name,read_json(run/z[role]['path']),profile,63.5)
        self.assertEqual({s:z[s]['pcm']['frames'] for s in ('bass','drums','other','vocals')},{s:int(44100*63.5) for s in ('bass','drums','other','vocals')})
        run,roles=track('shorter');stage_major_run.stand_ins(run,roles,cfg,360,192*1024**2,lambda path:60.0)   # no stand-in span past the probed source
        self.assertEqual([(s['start'],s['end']) for s in read_json(run/roles['admitted-01']['asr_omni_raw']['path'])['segments']],[(0,20),(20,40),(40,60)])
if __name__=='__main__':unittest.main()
