"""Prepare a six-song actual historical A evidence handoff. Read-only; no models.
Use the original A runtime, NOT the B runtime or a substituted manifest.
"""
import argparse,hashlib,json,os,pathlib,sqlite3,sys,collections
from resolve_scope import FREEZE,MANIFEST,read_pinned,resolve,require
from build_human_package import sha
P=pathlib.Path
A_MANIFEST='9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa'
A_DB='7bcc4c8f727a162ee289270839f0d4bcee3514f846fa93ddb2b97a2624671dd5'
CANDIDATE_DB='4fe7da666d292be0824b7d308352877ffcdc98b58f0a6b36b7c29dfefbe95055'
B_HEAD='a2747e4d2514c249766599df206a434dd21530ee'
B_TREE='a42318802ef99edaa7f59912b4ef8ebe3f65699e'
B_MANIFEST='2644fee324e6eeb20c16df808f903896a342fc0e47a0269084601b9178c9738a'
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def write(p,x):
    with p.open('x',encoding='utf8') as f:f.write(canonical(x))
def readonly(p,pin):
    require(p.is_file() and not p.is_symlink() and p.stat().st_mode&0o077==0 and sha(p)==pin,'private DB pin')
    require(not P(str(p)+'-wal').exists() or P(str(p)+'-wal').stat().st_size==0,'nonquiescent DB')
    db=sqlite3.connect(p.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    db.execute('PRAGMA query_only=ON');require(db.execute('PRAGMA integrity_check').fetchone()[0]=='ok','DB integrity');return db
def runtime_pin(root,pin):
    f=root/'SHA256SUMS';require(sha(f)==pin,'runtime manifest')
    entries=f.read_text().splitlines();require(bool(entries),'manifest entries')
    for line in entries:
        h,n=line.split('  ',1);p=root/n
        require(not P(n).is_absolute() and '..' not in P(n).parts and p.is_file() and not p.is_symlink() and sha(p)==h,'runtime file drift')
    return len(entries)
def link_rows(rows,units,bindings):
    """Attach context separately: never label clip candidates as original whole-song stage output."""
    expected={(u,role) for u in units for role in ('lyrics','music')}
    counts=collections.Counter();links=[]
    for u,h,a,b,ch,role,provider,model,run,inputpin,bundlepin,value,authority,claims in rows:
        require(u in units and (h,a,b,ch)==units[u] and authority=='NOT_ADMITTED' and claims==0,'clip observation binding')
        ctx=bindings[h]
        stage={'omni':'asr_omni','whisper':'asr_whisper'}.get(provider) if role=='lyrics' else 'harmony_structure' if provider.startswith('algorithm:') else None
        links.append(dict(unit=u,content_sha=h,interval_ms=[a,b],clip_sha256=ch,role=role,provider=provider,model=model,run_id=run,input_sha256=inputpin,bundle_sha256=bundlepin,value=json.loads(value),historical_context_identity=ctx['context_identity'],related_historical_stage=stage,relationship='RELATED_WHOLE_SONG_CONTEXT_NOT_SAME_STAGE_OUTPUT',authority='NOT_ADMITTED',acceptedClaims=0))
        counts[(u,role)]+=1
    require(set(counts)==expected and all(n==(3 if r=='lyrics' else 4) for (u,r),n in counts.items()),'exact linked candidate scope')
    return links
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for n in ('root','scope','candidate-db','a-runtime','out'):p.add_argument('--'+n,type=P,required=True)
    p.add_argument('--scope-pin',required=True);a=p.parse_args()
    require(a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'fresh private output')
    n=runtime_pin(a.a_runtime,A_MANIFEST);require(n==49,'A runtime files')
    sys.path.insert(0,str(a.a_runtime))
    from knowledge_consumption import runtime,replay,integrity
    from unified import identity
    f=a.root/'operator/research-203/reference-freeze';m=a.root/'operator/reference-clips-204'
    fr=read_pinned(f/'receipt.private.json',FREEZE);mp=fr['file_sha256']['mapping.private.json']
    mapping=read_pinned(f/'mapping.private.json',mp);manifest=read_pinned(m/'blind-manifest.private.json',MANIFEST)
    scope=read_pinned(a.scope,a.scope_pin);require(scope==resolve(mapping,manifest,MANIFEST),'scope drift')
    clips={x['unit']:x for x in manifest['units']}
    selected={x['unit']:(x['content_sha'],x['start_ms'],x['end_ms'],clips[x['unit']]['clip_sha256']) for x in mapping if x['partition']=='development-six'}
    songs={x[0] for x in selected.values()};require(len(selected)==24 and len(songs)==6 and set(selected)<=set(scope['units']),'six-song partition')
    dbpath=a.root/'gpu-a1-drive-six-196/observations.private.sqlite';bundle=runtime.load()
    contexts={};bindings={}
    with readonly(dbpath,A_DB) as db:
        rows=db.execute('SELECT c.source_id,c.plan,c.content_sha,b.context_identity FROM completion c JOIN completion_binding b USING(source_id,plan,content_sha)').fetchall()
        require(len(rows)==6 and {r[2] for r in rows}==songs,'exact accepted completions')
        for source,plan,h,ci in sorted(rows,key=lambda r:r[2]):
            integrity.check_source(db,source,h)
            _,inputs=integrity.read(db,h,'knowledge_context',ci,identity)
            require(plan==identity('plan',inputs['config']),'original completion plan')
            profile=inputs['profile'];require(profile['language']=='my' and inputs['mode']=='gpu' and set(inputs['backends'])=={'omni','whisper'},'accepted profile')
            binding,old,obs=replay.snapshot(db,bundle,profile,h,ci,expected_mode=inputs['mode'],expected_backends=inputs['backends'],expected_config=inputs['config'])
            require(len(obs)==10 and old['acceptedClaims']==0,'original stage coverage')
            contexts[h]=dict(binding=binding,plan=plan,profile=profile,mode=inputs['mode'],backends=inputs['backends'],duration_s=inputs['duration_s'],source_meta=inputs['source_meta'],observations=obs,original_review=old)
            bindings[h]=binding
    with readonly(a.candidate_db,CANDIDATE_DB) as db:
        require(db.execute('SELECT count(*) FROM observations').fetchone()[0]==224,'merged observation count')
        q='SELECT unit,content_sha,start_ms,end_ms,clip_sha256,role,provider,model,run_id,input_sha256,bundle_sha256,value_json,authority,accepted_claims FROM observations WHERE unit IN ('+','.join('?' for _ in selected)+') ORDER BY unit,role,provider'
        links=link_rows(db.execute(q,sorted(selected)).fetchall(),selected,bindings)
    require(len(links)==168 and sha(dbpath)==A_DB and sha(a.candidate_db)==CANDIDATE_DB,'immutable input readback')
    a.out.mkdir(mode=0o700)
    packet=dict(format='historical-a-replay-packet/1',a_runtime_manifest=A_MANIFEST,a_db_sha256=A_DB,candidate_db_sha256=CANDIDATE_DB,scope_sha256=a.scope_pin,manifest_sha256=MANIFEST,mapping_sha256=mp,contexts=contexts,clip_links=links,acceptedClaims=0)
    write(a.out/'packet.private.json',packet)
    contract=dict(format='ab-readonly-replay-contract/1',b_head=B_HEAD,b_tree=B_TREE,b_runtime_manifest=B_MANIFEST,a_runtime_manifest=A_MANIFEST,a_db_sha256=A_DB,candidate_db_sha256=CANDIDATE_DB,packet_sha256=sha(a.out/'packet.private.json'),scope_sha256=a.scope_pin,songs=6,clips=24,stage_rows=60,context_rows=6,candidate_rows=168,mode='CPU_READ_ONLY_HISTORICAL_REVIEW',gpu=False,model_execution=False,source_acquisition=False,reference_admission=False,acceptedClaims=0)
    write(a.out/'contract.private.json',contract)
    print(canonical(dict(status='A_ORIGINAL_BINDINGS_REPLAYED_B_EXECUTION_NOT_ADMITTED',songs=6,clips=24,stage_rows=60,context_rows=6,candidate_rows=168,packet_sha256=contract['packet_sha256'],contract_sha256=sha(a.out/'contract.private.json'),input_db_unchanged=True,heldout_audio_read=0,acceptedClaims=0)))
if __name__=='__main__':main()
