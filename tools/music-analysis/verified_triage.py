"""General bounded Myanmar dual-ASR triage from exact, fully replayed results."""
import argparse,collections,contextlib,hashlib,json,os,pathlib,sqlite3,tempfile,stat,shutil
import asr_quality,aggregate_completed,pilot_triage as tri
P=pathlib.Path
STAGES=frozenset(('acoustic','arrangement','asr_omni','asr_whisper','association_omni','association_whisper','harmony_structure','knowledge_context','production','separation','vocal_pitch'))

def fingerprint(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)

def sidecars(db):
    # An empty WAL may remain on a sealed historical DB. Nonempty WAL or
    # rollback journal is not covered by the main-file pin. SHM is not data
    # authority and is never read by the isolated immutable snapshot.
    for suffix in ('-wal','-journal'):
        p=P(str(db)+suffix)
        try:st=p.lstat()
        except FileNotFoundError:continue
        tri.check(stat.S_ISREG(st.st_mode) and st.st_size==0,'unsealed SQLite sidecar')

def verify_original(db,expected,stamp):
    sidecars(db)
    st=db.lstat()
    tri.check(stat.S_ISREG(st.st_mode) and fingerprint(st)==stamp and tri.digest(db)==expected,'database snapshot drift')
    sidecars(db)

def capture(db,dest,expected):
    tri.check(tri.hashid(expected),'database pin required')
    sidecars(db)
    fd=os.open(db,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno());stamp=fingerprint(st)
        tri.check(stat.S_ISREG(st.st_mode),'regular database required')
        with dest.open('xb') as out:shutil.copyfileobj(f,out,1024*1024)
        tri.check(fingerprint(os.fstat(f.fileno()))==stamp,'database snapshot drift')
    tri.check(tri.digest(dest)==expected,'database pin drift')
    verify_original(db,expected,stamp)
    return stamp

def verify_runtime(rt,manifest):
    tri.check(tri.digest(rt/'SHA256SUMS')==manifest,'runtime manifest drift')
    for line in (rt/'SHA256SUMS').read_text().splitlines():
        h,n=line.split('  ',1);p=(rt/n).resolve()
        tri.check(p.is_relative_to(rt) and tri.digest(p)==h,'runtime file drift')

def verify_scope(db,expected,plan):
    tri.check(tri.hashid(plan) and isinstance(expected,dict) and 1<=len(expected)<=50 and all(tri.hashid(k) and tri.hashid(v) for k,v in expected.items()) and len(set(expected.values()))==len(expected),'exact distinct cohort')
    tri.check(db.execute('pragma integrity_check').fetchall()==[('ok',)] and db.execute('pragma foreign_key_check').fetchall()==[],'database integrity')
    tri.check(dict(db.execute('select source_id,content_sha from source'))==expected,'source selection')
    rows=db.execute('select source_id,plan,content_sha from completion').fetchall()
    tri.check(len(rows)==len(expected) and all(p==plan and expected.get(s)==h for s,p,h in rows) and {s for s,p,h in rows}==set(expected),'exact completion selection')
    groups=collections.defaultdict(list)
    for h,n in db.execute('select content_sha,name from stage'):groups[h].append(n)
    tri.check(set(groups)==set(expected.values()) and all(len(names)==len(STAGES) and set(names)==STAGES for names in groups.values()),'exact per-content stage set')
    tri.check(not db.execute("select 1 from attempt where status='FAILED' limit 1").fetchone(),'unresolved failed attempt')
    return rows

def report(db,profile,expected,plan,manifest):
    from knowledge_consumption import integrity
    tri.check(profile['language']=='my' and profile['knowledge'],'Myanmar knowledge-enabled scope only')
    rows=verify_scope(db,expected,plan)
    # Both existing operators perform full semantic replay using the loaded
    # exact runtime. The report metrics are regenerated, not trusted inputs.
    a=asr_quality.report(db,profile,expected,plan)
    a['runtime_manifest']=manifest
    b=aggregate_completed.report(db,profile,plan,list(expected),2)
    m={}
    for s,p,h in rows:
        bind=db.execute('select content_sha,context_identity from completion_binding where source_id=? and plan=?',(s,p)).fetchone()
        tri.check(bind is not None and bind[0]==h and tri.hashid(bind[1]),'completion binding')
        def get(stage):
            result=db.execute('select identity,payload from stage where content_sha=? and name=?',(h,stage)).fetchall()
            tri.check(len(result)==1,'stage uniqueness')
            return result[0][0],tri.parse(result[0][1])
        hi,hp=get('harmony_structure');_,pp=get('vocal_pitch');_,ap=get('acoustic')
        m[h]={'context_identity':bind[1],'harmony_identity':hi,'harmony_sha256':integrity.digest(hp),'duration_s':ap['source_audio']['duration_s'],'frames':len(pp['frames']),'notes':len(pp['note_candidates'])}
    result=tri.summarize(a,b,m,plan,len(expected))
    return a,b,result

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    for n in ('runtime','runtime-manifest-sha256','profile','profile-sha256','expected','expected-sha256','db','db-sha256','plan','out'):parser.add_argument('--'+n,required=True)
    x=parser.parse_args()
    rt=P(x.runtime).resolve();db=P(x.db).resolve();out=P(x.out).absolute()
    tri.check(not out.exists() and not out.is_symlink() and out.parent.is_dir() and out.parent.stat().st_mode&0o077==0,'fresh output in private directory required')
    tri.check(tri.hashid(x.runtime_manifest_sha256) and tri.digest(rt/'SHA256SUMS')==x.runtime_manifest_sha256,'external runtime pin')
    u,m=asr_quality.load_runtime(rt)
    tri.check(m==x.runtime_manifest_sha256,'runtime pin drift')
    profile=u.lp.validate(tri.pinned(P(x.profile),x.profile_sha256));expected=tri.pinned(P(x.expected),x.expected_sha256)
    with tempfile.TemporaryDirectory(prefix='verified-triage-',dir=out.parent) as tmp:
        snapshot=P(tmp)/'snapshot.sqlite'
        stamp=capture(db,snapshot,x.db_sha256)
        # Only the copied, hash-verified main bytes are queried. SQLite cannot
        # consult the original WAL/SHM/journal, even if another writer starts.
        with contextlib.closing(sqlite3.connect(snapshot.as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
            c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
            a,b,result=report(c,profile,expected,x.plan,m)
        tri.check(tri.digest(snapshot)==x.db_sha256,'private snapshot drift')
        bundle=P(tmp)/'bundle';bundle.mkdir(mode=0o700)
        for n,v in [('asr.private.json',a),('aggregate.private.json',b),('triage.private.json',result)]:
            with (bundle/n).open('x') as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,allow_nan=False)
        receipt={'format':'verified-music-triage/2','status':'REPLAYED_REVIEW_QUEUES_ONLY','snapshot_policy':'PINNED_MAIN_COPY_IMMUTABLE_NO_NONEMPTY_WAL_OR_JOURNAL','plan':x.plan,'runtime_manifest_sha256':m,'profile_sha256':x.profile_sha256,'expected_sha256':x.expected_sha256,'db_sha256':x.db_sha256,'completed_sources':len(expected),'acceptedClaims':0,'cer':None,'file_sha256':{p.name:tri.digest(p) for p in bundle.iterdir()}}
        with (bundle/'receipt.private.json').open('x') as f:json.dump(receipt,f,sort_keys=True)
        verify_runtime(rt,m)
        tri.check(tri.digest(P(x.profile))==x.profile_sha256 and tri.digest(P(x.expected))==x.expected_sha256,'input drift')
        verify_original(db,x.db_sha256,stamp)
        tri.check(not out.exists() and not out.is_symlink(),'output appeared')
        bundle.rename(out)
    print(json.dumps(result['summary']|{'receipt_sha256':tri.digest(out/'receipt.private.json')},sort_keys=True))
if __name__=='__main__':main()
