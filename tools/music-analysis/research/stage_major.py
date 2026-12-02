"""Bounded stage-major research coordinator. No model dispatch in this module.
The journal is a private orchestration ledger, NOT the producer's observation
DB or knowledge admission. Concrete supervised phase adapters and final
semantic observation validation are required before integrated execution.
"""
import hashlib,json,os,pathlib,sqlite3,wave
P=pathlib.Path
STEMS=('bass','drums','other','vocals')
PHASES=(
 ('cpu',('source',),('acoustic','harmony_structure','production')),
 ('prepare',('source',),('separation_input',)),
 ('demucs',('separation_input',),STEMS),
 ('stem_cpu',STEMS,('arrangement','vocal_pitch','vocal16')),
 ('omni',('vocal16',),('asr_omni_raw',)),
 ('whisper',('vocal16',),('asr_whisper_raw',)),
 ('finalize',('source','acoustic','harmony_structure','production',*STEMS,'arrangement','vocal_pitch','asr_omni_raw','asr_whisper_raw'),('validated_observations',)),
)
WAV={'source':(44100,2),'separation_input':(44100,2),'vocal16':(16000,1),**{s:(44100,2) for s in STEMS}}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with P(p).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()
def ishash(x):return isinstance(x,str) and len(x)==64 and all(c in '0123456789abcdef' for c in x)
def read_json(p):
    def pairs(xs):
        z={}
        for k,v in xs:require(k not in z,'duplicate key');z[k]=v
        return z
    return json.loads(P(p).read_bytes(),object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
def audio_meta(p,rate,ch,max_seconds=120):
    with wave.open(str(p),'rb') as w:
        n=w.getnframes()
        require(w.getframerate()==rate and w.getnchannels()==ch and w.getsampwidth()==2 and w.getcomptype()=='NONE' and rate//2<=n<=max_seconds*rate,'PCM profile')
        left=n
        while left:
            take=min(left,16384);require(len(w.readframes(take))==take*ch*2,'PCM truncated');left-=take
    return {'frames':n,'rate':rate,'channels':ch}
def artifact(p,role,root,max_seconds=120,max_bytes=64*1024**2):
    p=P(p);root=P(root).resolve()
    require(p.is_absolute() and p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root),'artifact containment')
    size=p.stat().st_size;require(0<size<=max_bytes,'artifact size')
    info={'sha256':sha(p),'bytes':size,'path':str(p.relative_to(root))}
    if role in WAV:info['pcm']=audio_meta(p,*WAV[role],max_seconds)
    else:
        require(size<=16*1024**2,'JSON bound');require(isinstance(read_json(p),dict),'JSON object')
    require(sha(p)==info['sha256'],'artifact drift during read')
    return info
def check_duration(roles):
    s=roles['source']['pcm'];duration=s['frames']/s['rate']
    for n,a in roles.items():
        if n in WAV:
            p=a['pcm']
            require(abs(p['frames']/p['rate']-duration)<=1/p['rate'],'artifact duration mismatch')
def verify_roles(roles,root,max_seconds=120,max_bytes=64*1024**2):
    for role,a in roles.items():require(artifact(root/a['path'],role,root,max_seconds,max_bytes)==a,'artifact drift: '+role)
# Whole-track processing at any duration; the explicit profile only raises the
# input caps and is part of the plan identity. Mirrors the candidate's table.
DURATIONS={'standard-120':{'max_seconds':120,'max_bytes':64*1024**2},'long-360':{'max_seconds':360,'max_bytes':192*1024**2}}
def plan_duration(plan):
    d=plan.get('duration') or {'profile':'standard-120'}|DURATIONS['standard-120']   # format /1 plans are the accepted <=120s scope
    require(isinstance(d,dict) and isinstance(d.get('profile'),str) and d['profile'] in DURATIONS and d=={'profile':d['profile']}|DURATIONS[d['profile']],'duration profile')
    return d
def check_plan(plan):
    require(isinstance(plan,dict) and plan.get('format') in ('stage-major-synthetic/1','stage-major-synthetic/2'),'plan schema')
    base={'format','profile_sha256','source_manifest_sha256','phase_runtime','tracks'}
    require(set(plan)==base|({'duration'} if plan['format']=='stage-major-synthetic/2' else set()),'plan keys');plan_duration(plan)
    require(ishash(plan['profile_sha256']) and ishash(plan['source_manifest_sha256']),'plan pins')
    require(set(plan['phase_runtime'])=={n for n,_,_ in PHASES} and all(ishash(x) for x in plan['phase_runtime'].values()),'phase identities')
    require(isinstance(plan['tracks'],list) and len(plan['tracks'])==2,'two synthetic tracks only')
    require([t.get('id') for t in plan['tracks']]==['synthetic-a','synthetic-b'],'track order')
    require(all(set(t)=={'id','sha256'} and ishash(t['sha256']) for t in plan['tracks']) and len({t['sha256'] for t in plan['tracks']})==2,'distinct source pins')
def run(plan,root,sources,adapters,guard,validate_final):
    """One foreground caller. Adapters consume exact phase input refs, return
    {runtime, terminal, outputs}. terminal is an assertion, NOT proof of a
    real process terminal; integration must authenticate external receipts.
    No automatic resume or retry; failed run stays in private ledger.
    """
    check_plan(plan);pid=digest(plan);root=P(root).resolve();d=plan_duration(plan);ms=d['max_seconds'];mb=d['max_bytes']
    require(root.parent.is_dir() and root.parent.stat().st_mode&0o077==0 and not root.exists(),'fresh private root')
    require(set(sources)=={t['id'] for t in plan['tracks']} and set(adapters)=={n for n,_,_ in PHASES},'adapter or input coverage')
    vr=lambda r:verify_roles(r,root,ms,mb)
    root.mkdir(mode=0o700);db=sqlite3.connect(root/'orchestration.sqlite')
    db.executescript('CREATE TABLE phase (ordinal INTEGER PRIMARY KEY, name TEXT UNIQUE, receipt TEXT NOT NULL);CREATE TABLE completion (track TEXT PRIMARY KEY, plan TEXT NOT NULL, source_sha TEXT NOT NULL, measurement TEXT NOT NULL);')
    roles={}
    try:
        for t in plan['tracks']:
            sid=t['id'];src=P(sources[sid]);require(src.is_absolute() and src.is_file() and not src.is_symlink() and src.stat().st_size<=mb and sha(src)==t['sha256'],'source pin')
            # Copy only admitted bytes, not arbitrary remote paths. Bound copy.
            p=root/sid;p.mkdir(mode=0o700);dest=p/'source.wav'
            with src.open('rb') as fi,dest.open('xb') as fo:
                count=0
                for b in iter(lambda:fi.read(1<<20),b''):
                    count+=len(b);require(count<=mb,'copy cap');fo.write(b)
            require(sha(dest)==t['sha256'] and sha(src)==t['sha256'],'snapshot pin')
            dest.chmod(0o400);roles[sid]={'source':artifact(dest,'source',root,ms,mb)}
        for ordinal,(name,needs,outputs) in enumerate(PHASES):
            for r in roles.values():vr(r)
            guard(name,'before')
            work=root/('phase-'+name);work.mkdir(mode=0o700)
            inputs={sid:{k:r[k] for k in needs} for sid,r in roles.items()}
            # Callback gets serialized copy so it cannot mutate the ledger's refs.
            result=adapters[name](root,work,json.loads(canonical(inputs)))
            guard(name,'after')
            require(digest(plan)==pid,'plan drift')
            require(isinstance(result,dict) and set(result)=={'runtime','terminal','outputs'} and result['runtime']==plan['phase_runtime'][name] and ishash(result['terminal']),'phase receipt identity')
            require(set(result['outputs'])==set(roles),'phase output coverage')
            produced={}
            for sid,r in roles.items():
                vr(r)
                x=result['outputs'][sid];require(set(x)==set(outputs),'output role set')
                produced[sid]={}
                for role,path in x.items():
                    p=P(path);require(p.resolve().is_relative_to(work),'phase output containment')
                    a=artifact(p,role,root,ms,mb);produced[sid][role]=a;p.chmod(0o400)
                check_duration(r|produced[sid])
            require(len({a['path'] for v in produced.values() for a in v.values()})==sum(len(v) for v in produced.values()),'distinct artifact files')
            receipt={'phase':name,'plan':pid,'runtime':result['runtime'],'terminal':result['terminal'],'inputs':inputs,'outputs':produced}
            with db:db.execute('INSERT INTO phase VALUES(?,?,?)',(ordinal,name,canonical(receipt)))
            for sid in roles:roles[sid].update(produced[sid])
        # Final callback must validate original semantic payloads and source
        # dependencies. Never treat a successful GPU invocation as completion.
        for sid,r in roles.items():
            vr(r);validate_final(root,sid,r)
        guard('completion','before')
        require(digest(plan)==pid,'plan drift')
        for r in roles.values():vr(r)
        with db:
            for t in plan['tracks']:
                sid=t['id'];db.execute('INSERT INTO completion VALUES(?,?,?,?)',(sid,pid,t['sha256'],digest(roles[sid])))
        return {'status':'CANDIDATE_ARTIFACTS_COMPLETE','plan':pid,'tracks':len(roles),'phases':len(PHASES),'acceptedClaims':0}
    except Exception as e:
        return {'status':'HOLD_FAILED','plan':pid,'error':type(e).__name__+': '+str(e)[:240],'acceptedClaims':0}
    finally:db.close()
