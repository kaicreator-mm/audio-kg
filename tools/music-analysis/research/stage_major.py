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
# Two source kinds. Synthetic plans carry the sealed pair of PCM fixtures. An
# admitted plan carries the exact original bytes of privately admitted real
# contents (opaque ids, at most the eleven technically processed songs); those
# bytes are never WAV and are decoded by the unchanged consumers, as the
# producer does. Nothing of an admitted plan is publishable.
ADMITTED_FORMAT='stage-major-admitted/1';ADMITTED_MAX=11
def track_ids(kind,n):
    """Exact ordered track ids of a source kind."""
    return ['synthetic-a','synthetic-b'] if kind=='synthetic' else ['admitted-%02d'%i for i in range(1,n+1)]
def track_ids_ok(ids):
    """The ordered ids the coordinator, a request and every child must carry."""
    return ids==track_ids('synthetic',2) or (isinstance(ids,list) and 1<=len(ids)<=ADMITTED_MAX and ids==track_ids('admitted',len(ids)))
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
def artifact(p,role,root,max_seconds=120,max_bytes=64*1024**2,source_pcm=True):
    """source_pcm=False only for the source role of an admitted plan: the
    original bytes, bounded by size and pinned by hash, carry no PCM header."""
    p=P(p);root=P(root).resolve()
    require(p.is_absolute() and p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root),'artifact containment')
    size=p.stat().st_size;require(0<size<=max_bytes,'artifact size')
    info={'sha256':sha(p),'bytes':size,'path':str(p.relative_to(root))}
    if role=='source' and not source_pcm:pass
    elif role in WAV:info['pcm']=audio_meta(p,*WAV[role],max_seconds)
    else:
        require(size<=16*1024**2,'JSON bound');require(isinstance(read_json(p),dict),'JSON object')
    require(sha(p)==info['sha256'],'artifact drift during read')
    return info
def check_duration(roles,duration=None):
    """The WAV artifacts of one track share the source duration. With a PCM
    source every one lies within a frame of it. With admitted original bytes
    the decoded separation input is the reference for every later artifact,
    and itself lies within the producer's bound (0.5 s, as its stem check) of
    the probed source duration; before anything is decoded there is nothing
    to compare."""
    s=roles['source'].get('pcm')
    if s is not None:ref=s['frames']/s['rate']
    else:
        sep=roles.get('separation_input')
        if sep is None:return
        require(isinstance(duration,(int,float)) and not isinstance(duration,bool) and duration>0,'probed source duration')
        ref=sep['pcm']['frames']/sep['pcm']['rate'];require(abs(ref-duration)<=0.5,'decoded duration differs from the source')
    for n,a in roles.items():
        if n in WAV and a.get('pcm') is not None:   # the original bytes of an admitted source carry no PCM header
            p=a['pcm']
            require(abs(p['frames']/p['rate']-ref)<=1/p['rate'],'artifact duration mismatch')
def verify_roles(roles,root,max_seconds=120,max_bytes=64*1024**2,source_pcm=True):
    for role,a in roles.items():require(artifact(root/a['path'],role,root,max_seconds,max_bytes,source_pcm)==a,'artifact drift: '+role)
# Whole-track processing at any duration; the explicit profile only raises the
# input caps and is part of the plan identity. Mirrors the candidate's table.
DURATIONS={'standard-120':{'max_seconds':120,'max_bytes':64*1024**2},'long-360':{'max_seconds':360,'max_bytes':192*1024**2}}
def plan_duration(plan):
    d=plan.get('duration') or {'profile':'standard-120'}|DURATIONS['standard-120']   # format /1 plans are the accepted <=120s scope
    require(isinstance(d,dict) and isinstance(d.get('profile'),str) and d['profile'] in DURATIONS and d=={'profile':d['profile']}|DURATIONS[d['profile']],'duration profile')
    return d
def check_plan(plan):
    require(isinstance(plan,dict) and plan.get('format') in ('stage-major-synthetic/1','stage-major-synthetic/2',ADMITTED_FORMAT),'plan schema')
    admitted=plan['format']==ADMITTED_FORMAT
    base={'format','profile_sha256','source_manifest_sha256','phase_runtime','tracks'}
    extra=({'duration'} if plan['format']!='stage-major-synthetic/1' else set())|({'admission'} if admitted else set())
    require(set(plan)==base|extra,'plan keys');plan_duration(plan)
    require(ishash(plan['profile_sha256']) and ishash(plan['source_manifest_sha256']),'plan pins')
    require(set(plan['phase_runtime'])=={n for n,_,_ in PHASES} and all(ishash(x) for x in plan['phase_runtime'].values()),'phase identities')
    require(isinstance(plan['tracks'],list),'track list')
    ids=[t.get('id') if isinstance(t,dict) else None for t in plan['tracks']]
    # Synthetic: exactly the sealed pair. Admitted: one to ADMITTED_MAX opaque ids in order.
    require((len(ids)==2 if not admitted else 1<=len(ids)<=ADMITTED_MAX) and ids==track_ids('admitted' if admitted else 'synthetic',len(ids)),'track set/order')
    require(all(isinstance(t,dict) and set(t)=={'id','sha256'} and ishash(t['sha256']) for t in plan['tracks']) and len({t['sha256'] for t in plan['tracks']})==len(plan['tracks']),'distinct source pins')
    if admitted:
        a=plan['admission']   # the private admission receipt this plan may run under
        require(isinstance(a,dict) and set(a)=={'issue','comment_id','receipt_sha256'} and type(a['issue']) is int and a['issue']>0 and isinstance(a['comment_id'],str) and a['comment_id'].isdigit() and ishash(a['receipt_sha256']),'admission binding')
def run(plan,root,sources,adapters,guard,validate_final,probe=None):
    """One foreground caller. Adapters consume exact phase input refs, return
    {runtime, terminal, outputs}. terminal is an assertion, NOT proof of a
    real process terminal; integration must authenticate external receipts.
    No automatic resume or retry; failed run stays in private ledger.
    Admitted original bytes need probe(path), the producer's probed duration
    of the source; it is measured from each snapshot, never taken from a
    manifest.
    """
    check_plan(plan);pid=digest(plan);root=P(root).resolve();d=plan_duration(plan);ms=d['max_seconds'];mb=d['max_bytes']
    pcm=plan['format']!=ADMITTED_FORMAT;require(pcm or callable(probe),'admitted sources need a duration probe')
    require(root.parent.is_dir() and root.parent.stat().st_mode&0o077==0 and not root.exists(),'fresh private root')
    require(set(sources)=={t['id'] for t in plan['tracks']} and set(adapters)=={n for n,_,_ in PHASES},'adapter or input coverage')
    vr=lambda r:verify_roles(r,root,ms,mb,pcm);durations={}
    root.mkdir(mode=0o700);db=sqlite3.connect(root/'orchestration.sqlite')
    db.executescript('CREATE TABLE phase (ordinal INTEGER PRIMARY KEY, name TEXT UNIQUE, receipt TEXT NOT NULL);CREATE TABLE completion (track TEXT PRIMARY KEY, plan TEXT NOT NULL, source_sha TEXT NOT NULL, measurement TEXT NOT NULL);')
    roles={}
    try:
        for t in plan['tracks']:
            sid=t['id'];src=P(sources[sid]);require(src.is_absolute() and src.is_file() and not src.is_symlink() and src.stat().st_size<=mb and sha(src)==t['sha256'],'source pin')
            # Copy only admitted bytes, not arbitrary remote paths. Bound copy.
            p=root/sid;p.mkdir(mode=0o700);dest=p/('source'+src.suffix.lower())   # an admitted original keeps its container suffix; a fixture is .wav
            with src.open('rb') as fi,dest.open('xb') as fo:
                count=0
                for b in iter(lambda:fi.read(1<<20),b''):
                    count+=len(b);require(count<=mb,'copy cap');fo.write(b)
            require(sha(dest)==t['sha256'] and sha(src)==t['sha256'],'snapshot pin')
            dest.chmod(0o400);roles[sid]={'source':artifact(dest,'source',root,ms,mb,pcm)}
            if not pcm:
                durations[sid]=probe(dest);require(isinstance(durations[sid],(int,float)) and not isinstance(durations[sid],bool) and .5<=durations[sid]<=ms,'admitted source duration')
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
                    a=artifact(p,role,root,ms,mb,pcm);produced[sid][role]=a;p.chmod(0o400)
                check_duration(r|produced[sid],durations.get(sid))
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
