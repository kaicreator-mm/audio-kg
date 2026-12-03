#!/usr/bin/env python3
"""Private per-track stage pipeline, bounded batches; no automatic claims."""
import argparse,contextlib,fcntl,hashlib,importlib.metadata as md,json,math,os,pathlib,shutil,sqlite3,subprocess,sys,tempfile,time
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import acoustic, language_profile as lp, knowledge_bridge as kb
from knowledge_consumption import runtime as kr, integrity, request_plan
P=pathlib.Path; HERE=P(__file__).resolve().parent
PROFILE='music-analysis-v2'
DEFAULT_PROFILE=lp.load(HERE/'profiles/my.json')
REMOTE=DEFAULT_PROFILE['remote'] # legacy fixture alias, never runtime source

def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def hash_json(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def run(args,timeout=180):return subprocess.run([str(x) for x in args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout).stdout

def open_db(path):
    db=sqlite3.connect(path,timeout=30);db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA foreign_keys=ON');db.executescript('''CREATE TABLE IF NOT EXISTS stage (content_sha TEXT NOT NULL,name TEXT NOT NULL,identity TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(content_sha,name,identity));CREATE TABLE IF NOT EXISTS source (source_id TEXT PRIMARY KEY,content_sha TEXT NOT NULL);CREATE TABLE IF NOT EXISTS attempt(source_id TEXT NOT NULL,stage TEXT NOT NULL,status TEXT NOT NULL,error TEXT,updated REAL NOT NULL,PRIMARY KEY(source_id,stage));CREATE TABLE IF NOT EXISTS completion (source_id TEXT NOT NULL,plan TEXT NOT NULL,content_sha TEXT NOT NULL,PRIMARY KEY(source_id,plan));''');integrity.create(db);return db

def valid_hash(s):return isinstance(s,str) and len(s)==64 and all(x in '0123456789abcdef' for x in s)
def validated_manifest(m,profile=DEFAULT_PROFILE):
    remote=profile['remote']
    if m.get('profile')!='music-acoustic-v2' or m.get('remote')!=remote or not isinstance(m.get('audio'),list):raise ValueError('manifest identity')
    ids=set(); paths=set();groups={}
    for r in m['audio']:
        p=r['path'];q=pathlib.PurePosixPath(p);size=r['size'];s=r['id']
        if q.is_absolute() or '..' in q.parts or any(ord(c)<32 for c in p) or q.suffix.lower() not in acoustic.AUDIO_EXT or not isinstance(size,int) or size<0 or not valid_hash(s) or s in ids or p in paths:raise ValueError('invalid manifest entry')
        expected=acoustic.stable_hash(remote+'\0'+p+'\0'+str(size)+'\0'+str(r['mtime'] or ''))
        if s!=expected:raise ValueError('manifest record drift')
        ids.add(s);paths.add(p);groups.setdefault(str(q.parent),[]).append(r)
    ordered=[]
    for i in range(max(map(len,groups.values()),default=0)):
        ordered.extend(g[i] for _,g in sorted(groups.items(),key=lambda kv:acoustic.stable_hash(kv[0])) if i<len(g))
    return ordered

def read_receipt(p):
    x=json.loads(p.read_text());return hash_json(x)
def identity(name,inputs):return hash_json({'profile':PROFILE,'stage':name,'code':acoustic.digest(HERE/'SHA256SUMS') if (HERE/'SHA256SUMS').is_file() else hash_json({p.name:acoustic.digest(p) for p in HERE.glob('*.py')}),'inputs':inputs})
def stage(db,source,h,name,inputs,fn,validator=None):
    with db:integrity.bind_source(db,source,h)
    integrity.check_content_sources(db,h)
    key=identity(name,inputs);hit=db.execute('SELECT payload FROM stage WHERE content_sha=? AND name=? AND identity=?',(h,name,key)).fetchone()
    if hit:
        try:
            out,stored_inputs=integrity.read(db,h,name,key,identity)
            if stored_inputs!=inputs:raise ValueError("stage input drift")
            integrity.check_history(db,h,name,key,out,identity)
            if validator:validator(out)
        except Exception as e:
            with db:db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source,name,'FAILED',type(e).__name__,time.time()))
            raise
        with db:db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source,name,'REUSED',None,time.time()))
        return out,key
    try:
        out=fn()
        if validator:validator(out)
        integrity.check_history(db,h,name,key,out,identity)
        data=canonical(out)
        with db:
            db.execute('INSERT INTO stage VALUES(?,?,?,?)',(h,name,key,data));db.execute('INSERT INTO stage_binding VALUES(?,?,?,?,?)',(h,name,key,canonical(inputs),integrity.digest(out)));integrity.anchor(db,h,name,key,source,inputs,out);db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source,name,'DONE',None,time.time()))
        return out,key
    except Exception as e:
        with db:db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(source,name,'FAILED',type(e).__name__,time.time()))
        raise

def transcript(x,duration,model,profile=DEFAULT_PROFILE):
    if model not in ('whisper-large-v3','omniASR_CTC_1B_v2'):raise ValueError('unsupported transcript model')
    return kr.validate_observation('asr_whisper' if model=='whisper-large-v3' else 'asr_omni',x,profile,duration)

def whisper_candidate(raw,duration,profile=DEFAULT_PROFILE):
    # No clamping or guessed text/timing. Keep accepted decoder segments
    # byte-for-byte equivalent, record only metadata/digest for abstentions.
    ob=kr.observation
    ob.check(ob.bound(duration,.5,600) and ob.fields(raw,{'status','model','language','time_kind','segments'}) and ob.seq(raw['segments']) and len(raw['segments'])<=10000,'Whisper raw envelope')
    kept=[];rejected=[];prev=0
    for i,s in enumerate(raw['segments']):
        ob.whisper_raw_segment(s)
        ob.check(s['start']>=prev-.5,'decoder raw segment order');prev=s['start']
        if s['end']>duration+1:
            rejected.append({'index':i,'start':s['start'],'end':s['end'],'reason':ob.WHISPER_ABSTENTION_REASON,'text_codepoint_count':len(s['text']),'raw_segment_sha256':hash_json(s)})
        else:kept.append(s)
    candidate=raw|{'segments':kept}
    if rejected:candidate['decoder_abstention']={'policy':'whisper-duration-abstention/1','source_duration_s':duration,'raw_segment_count':len(raw['segments']),'rejected_segments':rejected}
    return transcript(candidate,duration,'whisper-large-v3',profile)

def guard(root,day,gpu=False,profile=DEFAULT_PROFILE):
    if shutil.disk_usage(root).free<12*1024**3:raise RuntimeError('DISK_GUARD')
    if not lp.open_window(profile,day):raise RuntimeError('WINDOW_CLOSED')
    if gpu and not acoustic.gpu_idle():raise RuntimeError('GPU_BUSY_OR_UNKNOWN')

def gpu_stage_guard(root,day,profile=DEFAULT_PROFILE):
    # Subprocess termination can precede NVML's idle readback. Keep the original
    # limits and recheck disk/window at every sample; do not retry inference.
    consecutive=0
    for i in range(30):
        try:guard(root,day,True,profile)
        except RuntimeError as e:
            if str(e)!='GPU_BUSY_OR_UNKNOWN':raise
            consecutive=0
        else:
            consecutive+=1
            if consecutive==3:return
        if i<29:time.sleep(2)
    raise RuntimeError('GPU_BUSY_OR_UNKNOWN')

def worker(python,action,modelroot,src,dst,root,day,profile=DEFAULT_PROFILE):
    gpu_stage_guard(root,day,profile)
    run([python,HERE/'workers.py',action,modelroot,src,dst,'--language',profile['language']],900)

def transcode(src,dst,sr,channels):
    run(['ffmpeg','-nostdin','-v','error','-i',src,'-map','0:a:0','-t','600','-ac',str(channels),'-ar',str(sr),'-c:a','pcm_s16le',dst],180)

def plan_config(x):
    models={}
    if x.gpu_root:models['demucs_whisper_receipt']=read_receipt(x.gpu_root/'model-receipt.json')
    if x.omni_root:models['omni_receipt']=read_receipt(x.omni_root/'omni-receipt.json')
    return {'mode':x.mode,'asr':x.asr,'models':models,'profile':x.profile,'knowledge_bundle_sha256':x.knowledge['sha256'] if x.knowledge else None,'cpu_packages':{k:md.version(k) for k in ('numpy','scipy','librosa','soundfile','numba','llvmlite')},'ffmpeg':run(['ffmpeg','-version']).decode().splitlines()[0]}

def track(db,source_id,src,work,x,config,*,lifecycle=None):
    x.last_context_identity=None
    import features as f
    profile=getattr(x,'profile',DEFAULT_PROFILE); lang=lp.language(profile); knowledge=getattr(x,'knowledge',None); measured={}; plans={}
    if profile.get('analysis_targets') and knowledge is None:raise ValueError('explicit targets require knowledge')
    if knowledge is not None:request_plan.require_ready(request_plan.plan(knowledge,profile,x.mode,getattr(x,'asr',[])))
    def prepare(name):
        if knowledge is None:return None
        plan=kr.method_plan(knowledge,profile,name,x.mode,getattr(x,'asr',[]),kr.from_db(db,h,measured,profile,dur))
        plans[name]=plan
        if plan['route'] not in ('RUN_BOUNDED_CANDIDATE','DEFERRED_MISSING_CANDIDATE_INPUT','SKIP_KNOWN_SILENCE'):
            raise ValueError('knowledge method precondition: '+plan['route'])
        return plan
    def record(name,inputs,fn):
        if lifecycle is not None:lifecycle.begin(name)
        plan=plans.get(name) or prepare(name)
        if plan is not None and plan['route']=='SKIP_KNOWN_SILENCE':
            fn=lambda:{'status':'NEAR_SILENCE','chord_windows':[],'boundary_candidates_s':[],'repetition_pairs':[]}
        if plan is not None and plan['route']=='DEFERRED_MISSING_CANDIDATE_INPUT':
            fn=lambda:{'status':'DEFERRED_MISSING_CANDIDATE_INPUT','reason':plan['reason'],'segments':[],'syllable_alignment':None}
        if plan is not None:inputs=inputs|{'knowledge_method':plan,'knowledge_profile':profile,'duration_s':dur,'source_meta':source_meta,'plan_config_sha256':integrity.digest(config),'ordinal':len(measured),'prior_measurements':{n:{'identity':r['identity'],'payload_sha256':integrity.digest(r['payload'])} for n,r in measured.items()}}
        def validate_candidate(out):
            kr.validate_observation(name,out,profile,dur,plan,source_meta)
            kr.observation.validate_cross(name,out,measured)
        if lifecycle is not None:lifecycle.check_stage(name,identity(name,inputs))
        out,key=stage(db,source_id,h,name,inputs,fn,validator=validate_candidate if knowledge is not None else None);measured[name]={'identity':key,'payload':out}
        if lifecycle is not None:lifecycle.record(name,key)
        return out,key
    def interpret():
        if knowledge is not None:
            refs={n:r for n,m in measured.items() if (r:=kr.reference_for(x.root,h,profile['language'],n,m['identity']))}
            obs=kr.from_db(db,h,measured,profile,dur)
            inputs={'format':'knowledge-context-binding/4','bundle':knowledge['sha256'],'profile':profile,'duration_s':dur,'source_meta':source_meta,'mode':x.mode,'backends':list(x.asr),'config':config,'measurements':{n:{'identity':r['identity'],'payload_sha256':integrity.digest(r['payload'])} for n,r in obs.items()},'measurement_order':list(obs),'plans':plans,'reference_receipts':{n:r['receipt_sha256'] for n,r in refs.items()}}
            expected=kr.review(knowledge,profile,obs,plans,h,refs,x.mode,x.asr)
            request_plan.require_complete(expected['requested_targets'])
            def validate_context(actual):
                if canonical(actual)!=canonical(expected):raise ValueError('knowledge context drift')
            stage(db,source_id,h,'knowledge_context',inputs,lambda:expected,validator=validate_context)
            return identity('knowledge_context',inputs)
    h=acoustic.digest(src);source_meta=acoustic.probe(src);dur=source_meta['duration_s'];cpu=config['cpu_packages']|{'ffmpeg':config['ffmpeg']}
    if knowledge is not None:kr.observation.validate_source_meta(source_meta,dur)
    with db:integrity.bind_source(db,source_id,h)
    integrity.check_content_sources(db,h)
    guard(x.root,x.date,profile=profile)
    record('acoustic',cpu,lambda:f.basic(src));record('harmony_structure',cpu,lambda:f.harmonic_structure(src));record('production',cpu,lambda:f.production(src))
    if x.mode=='cpu':x.last_context_identity=interpret();return h
    # Work directory owned solely by this track. Recreate temporary stems if later stage failed;
    # successful database stages are reused, not treated as complete whole tracks.
    inp=work/'track.wav';transcode(src,inp,44100,2);out=work/'separated';out.mkdir()
    prepare('separation')
    if lifecycle is not None:lifecycle.begin('separation')
    stems=lifecycle.reuse_stems(db,inp,config) if lifecycle is not None else None
    if stems is None:
        worker(x.gpu_root/'venv/bin/python','separate',x.gpu_root,inp,out,x.root,x.date,profile)
        stems={name:out/'955717e8'/'track'/(name+'.wav') for name in ('vocals','bass','drums','other')}
    if any(not p.is_file() or abs(acoustic.probe(p)['duration_s']-dur)>.5 for p in stems.values()):raise ValueError('invalid stem output')
    stemhash={k:acoustic.digest(p) for k,p in stems.items()};si={'model':config['models']['demucs_whisper_receipt'],'stems':stemhash}
    record('separation',si,lambda:{'status':'ESTIMATED_STEMS','stems':stemhash,'duration_s':dur})
    if lifecycle is not None:lifecycle.retain_stems(inp,stems,stemhash,config)
    guard(x.root,x.date,profile=profile);record('arrangement',cpu|si,lambda:f.arrangement(stems))
    p,pk=record('vocal_pitch',cpu|si,lambda:f.pitch(stems['vocals']))
    for model in x.asr:
        mid='whisper-large-v3' if model=='whisper' else 'omniASR_CTC_1B_v2';root=x.gpu_root if model=='whisper' else x.omni_root
        def infer():
            dest=work/(model+'.json');audio=work/'vocal16.wav'
            if not audio.exists():transcode(stems['vocals'],audio,16000,1)
            worker(root/'venv/bin/python',model,root,audio,dest,x.root,x.date,profile)
            raw=strict_json(dest.read_bytes())
            return whisper_candidate(raw,dur,profile) if model=='whisper' else transcript(raw,dur,mid,profile)
        tr,tk=record('asr_'+model,si|{'language':lang,'asr_model':config['models']['demucs_whisper_receipt' if model=='whisper' else 'omni_receipt']},infer)
        record('association_'+model,{'pitch':pk,'asr':tk,'language':lang},lambda:f.link_text_pitch(tr,p,language=profile['language']))
    x.last_context_identity=interpret();return h

def smoke_receipt_path(x,pid):return x.root/('synthetic-gpu-'+pid+'.json')
def require_smoke(x,pid):
    p=smoke_receipt_path(x,pid)
    if not p.is_file() or json.loads(p.read_text())!={'status':'GPU_SYNTHETIC_SMOKE_PASSED','plan_identity':pid}:raise RuntimeError('GPU_SMOKE_REQUIRED')
def synthetic_smoke(x,cfg,pid,work):
    import numpy as np
    import soundfile as sf
    # Non-song synthetic test, isolated DB; does not contribute to corpus or accuracy.
    with tempfile.TemporaryDirectory(prefix='smoke-',dir=work) as td:
        td=P(td);src=td/'synthetic.wav';t=np.arange(6*22050)/22050
        sf.write(src,.15*np.sin(2*np.pi*440*t)+.05*np.sin(2*np.pi*220*t),22050)
        with contextlib.closing(open_db(td/'smoke.sqlite')) as db:track(db,'synthetic',src,td,x,cfg)
    p=smoke_receipt_path(x,pid);tmp=p.with_suffix('.part');tmp.write_text(canonical({'status':'GPU_SYNTHETIC_SMOKE_PASSED','plan_identity':pid}));os.replace(tmp,p)
    print(canonical({'status':'GPU_SYNTHETIC_SMOKE_PASSED','plan_identity':pid,'accuracy_validated':False}),flush=True)
    return 0

def bind_profile(root,profile):
    p=root/'profile.identity.json';data=canonical(profile)
    if p.exists():
        if p.read_text()!=data:raise ValueError('runtime profile mismatch; use separate private root')
    else:
        if (root/'observations.private.sqlite').exists():raise ValueError('unbound legacy DB; use fresh runtime root')
        with p.open('x',encoding='utf-8') as f:f.write(data)

def verify_completion(db,source_id,pid,knowledge,profile,mode,backends,config):
    row=db.execute('SELECT content_sha FROM completion WHERE source_id=? AND plan=?',(source_id,pid)).fetchone()
    if not row:
        if db.execute("SELECT 1 FROM completion_binding WHERE source_id=? AND plan=?",(source_id,pid)).fetchone():raise ValueError("completion binding missing/drift")
        return False
    integrity.check_source(db,source_id,row[0])
    if knowledge:
        if pid!=identity('plan',config):raise ValueError('completion plan identity drift')
        from knowledge_consumption import replay
        original=db.execute('SELECT content_sha,context_identity FROM completion_binding WHERE source_id=? AND plan=?',(source_id,pid)).fetchone()
        if not original or original[0]!=row[0] or db.execute('SELECT content_sha FROM source WHERE source_id=?',(source_id,)).fetchone()!=row:raise ValueError('completion binding missing/drift')
        replay.snapshot(db,knowledge,profile,*original,expected_mode=mode,expected_backends=backends,expected_config=config)
    return True

class SourceContentMismatch(ValueError):
    """Private selected source differs from its preauthorized bytes."""

def strict_json(raw):
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out:raise ValueError('duplicate JSON key')
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=unique)

def pinned_json(path,sha):
    if not valid_hash(sha):raise ValueError('missing input SHA256 pin')
    raw=P(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('selected input pin mismatch')
    return strict_json(raw)

def selected_inputs(x):
    ordered=validated_manifest(pinned_json(x.manifest,x.manifest_sha256),x.profile)
    expected=pinned_json(x.expected_content,x.expected_content_sha256)
    if not isinstance(expected,dict) or not 1<=len(expected)<=50 or any(not valid_hash(k) or not valid_hash(v) for k,v in expected.items()) or set(expected)!={r['id'] for r in ordered}:
        raise ValueError('expected source/content selection mismatch')
    if not valid_hash(x.expected_plan):raise ValueError('missing exact plan pin')
    return ordered,expected

def check_selection_db(db,pid,expected):
    # All existing rows in this private execution root must belong to this selection.
    for sid,h in db.execute('SELECT source_id,content_sha FROM source'):
        if expected.get(sid)!=h:raise SourceContentMismatch('existing source outside expected selection/content')
    for table in ('completion','completion_binding'):
        for sid,plan,h in db.execute('SELECT source_id,plan,content_sha FROM '+table):
            if plan!=pid or expected.get(sid)!=h:raise SourceContentMismatch('existing completion outside expected plan/content')

def batch(x):
    # Validate pins and exact selection before creating any output or invoking workers.
    if not x.synthetic_smoke:
        ordered,expected=selected_inputs(x)
    if x.profile.get('analysis_targets') and not x.knowledge:raise ValueError('explicit targets require knowledge')
    if x.knowledge:request_plan.require_ready(request_plan.plan(x.knowledge,x.profile,x.mode,x.asr))
    x.root.mkdir(parents=True,exist_ok=True);os.chmod(x.root,0o700);work=x.root/'work';work.mkdir(exist_ok=True)
    with open(x.root/'pipeline.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        bind_profile(x.root,x.profile)
        # Cooperate with both previously deployed runners; external GPU jobs need owner coordination.
        with contextlib.ExitStack() as stack:
            if x.mode=='gpu':
                for p in (x.gpu_root/'gpu.lock',P.home()/'audio-kg-mm-pilot-v1/pilot.lock'):
                    if not p.parent.is_dir():raise ValueError('missing legacy lock parent')
                    fd=stack.enter_context(open(p,'a'));fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            (gpu_stage_guard(x.root,x.date,x.profile) if x.mode=='gpu' else guard(x.root,x.date,False,x.profile));cfg=plan_config(x);pid=identity('plan',cfg)
            if x.synthetic_smoke:return synthetic_smoke(x,cfg,pid,work)
            if pid!=x.expected_plan:raise ValueError('selected execution plan drift')
            if x.mode=='gpu':require_smoke(x,pid)
            db=stack.enter_context(contextlib.closing(open_db(x.root/'observations.private.sqlite')))
            check_selection_db(db,pid,expected)
            stats=Counter();attempt=0
            for r in ordered:
                if attempt>=x.limit:break
                if verify_completion(db,r['id'],pid,x.knowledge,x.profile,x.mode,x.asr,cfg):continue
                if x.mode=='gpu':gpu_stage_guard(x.root,x.date,x.profile)
                else:guard(x.root,x.date,False,x.profile)
                if not 0<r['size']<=acoustic.MAX_BYTES:stats['OUT_OF_PROFILE']+=1;continue
                attempt+=1
                try:
                    with tempfile.TemporaryDirectory(prefix='track-',dir=work) as d:
                        d=P(d);src=d/('source'+P(r['path']).suffix.lower());run(['rclone','copyto','--no-traverse','--retries','1','--low-level-retries','1',x.profile['remote'].rstrip('/')+'/'+r['path'],src],180)
                        if src.stat().st_size!=r['size']:raise SourceContentMismatch('source size drift')
                        # A metadata ID and byte length are not content authority.
                        # No decode, stage write, source bind or inference before this check.
                        if acoustic.digest(src)!=expected[r['id']]:raise SourceContentMismatch('source content drift')
                        h=track(db,r['id'],src,d,x,cfg)
                        if h!=expected[r['id']]:raise SourceContentMismatch('producer content identity drift')
                        with db:
                            db.execute('INSERT INTO completion VALUES(?,?,?)',(r['id'],pid,h))
                            if x.knowledge:db.execute('INSERT INTO completion_binding VALUES(?,?,?,?)',(r['id'],pid,h,x.last_context_identity))
                    stats['DONE']+=1
                except Exception as e:
                    detail={'target_failure':e.code,'targets':e.details} if isinstance(e,request_plan.TargetFailure) else {}
                    with db:db.execute('INSERT OR REPLACE INTO attempt VALUES(?,?,?,?,?)',(r['id'],'track','FAILED',canonical(detail) if detail else type(e).__name__,time.time()))
                    stats['FAILED']+=1;print(canonical({'attempts':attempt,'counts':dict(stats),'error_type':type(e).__name__}|detail),flush=True)
                    if x.mode=='gpu' or isinstance(e,SourceContentMismatch):break
                print(canonical({'attempts':attempt,'counts':dict(stats)}),flush=True)
            print(canonical({'status':'BOUNDED_BATCH_FINISHED' if not stats['FAILED'] else 'BATCH_WITH_ERRORS','selected':attempt,'counts':dict(stats),'plan_identity':pid}),flush=True)
            return int(bool(stats['FAILED']))

def main():
    os.umask(0o077);a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--profile',type=P,required=True);a.add_argument('--knowledge-bundle',type=P);a.add_argument('--manifest',type=P);a.add_argument('--manifest-sha256');a.add_argument('--profile-sha256');a.add_argument('--expected-content',type=P);a.add_argument('--expected-content-sha256');a.add_argument('--expected-plan');a.add_argument('--synthetic-smoke',action='store_true');a.add_argument('--mode',choices=['cpu','gpu'],default='cpu');a.add_argument('--gpu-root',type=P);a.add_argument('--omni-root',type=P);a.add_argument('--asr',nargs='*',choices=['whisper','omni'],default=None);a.add_argument('--date');a.add_argument('--limit',type=int,default=5);x=a.parse_args()
    # Real execution consumes byte-pinned files; smoke intentionally has no corpus.
    if x.synthetic_smoke:
        if any((x.manifest,x.manifest_sha256,x.expected_content,x.expected_content_sha256,x.expected_plan,x.profile_sha256)):a.error('synthetic smoke must not carry corpus selection')
        x.profile=lp.load(x.profile)
    else:
        if not all((x.manifest,x.manifest_sha256,x.expected_content,x.expected_content_sha256,x.expected_plan,x.profile_sha256)):a.error('real execution requires pinned profile, manifest, expected content and exact plan')
        x.profile=lp.validate(pinned_json(x.profile,x.profile_sha256))
    if x.asr is None:x.asr=x.profile['asr_backends'] if x.mode=='gpu' else []
    if not set(x.asr)<=set(x.profile['asr_backends']):a.error('ASR backend not enabled by profile')
    if not x.profile['knowledge'] and x.knowledge_bundle:a.error('knowledge disabled by profile')
    # Legacy explicit bundle argument remains byte-checked; only the new pinned overlay drives runtime.
    if x.knowledge_bundle:kb.load(x.knowledge_bundle)
    if kr.APPROVED_REFERENCE_DIGESTS:raise RuntimeError('REFERENCE_REPLAY_CONTRACT_REQUIRED')
    x.knowledge=kr.load() if x.profile['knowledge'] else None
    if not 1<=x.limit<=50 or len(set(x.asr))!=len(x.asr):a.error('invalid limit/model set')
    if x.synthetic_smoke and x.mode!='gpu':a.error('GPU smoke requires GPU mode')
    if not x.synthetic_smoke and not x.manifest:a.error('manifest required for corpus processing')
    if x.mode=='gpu' and (not x.date or not x.gpu_root or ('omni' in x.asr and not x.omni_root) or (x.omni_root and 'omni' not in x.asr)):a.error('GPU date and model roots required')
    if x.mode=='cpu' and (x.asr or x.gpu_root or x.omni_root):a.error('GPU models require GPU mode')
    raise SystemExit(batch(x))
if __name__=='__main__':main()
