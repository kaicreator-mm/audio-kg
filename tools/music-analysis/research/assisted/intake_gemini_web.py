"""Exact Gemini web return intake and multi-provider candidate comparison.
Web access and model version are declared, not independently attested.
No formal reference/knowledge admission.
"""
import argparse,collections,hashlib,itertools,json,os,pathlib,sqlite3
from assisted_reference import require,valid_value,canon,norm,ishash
from build_human_package import verify_bundle,sha,distance,script_ratio,norm as textnorm
from collect_human_returns import resolve_context
from resolve_scope import read_pinned
P=pathlib.Path
PINS={'B01':'554bca99264475e2ae8663c2aa2851ea2746fe30c5873a71e1cef6ef55c7c146','B02':'032e71ab2a784e72c9839c0534bbbb1f8b798e81bd818350287fb7aa65a53b49','B03':'78c4d9ab629f5588cad18a55b0e8ad982aa2186681ab87c8b40cb416d758151b','B04':'dadb0fb5617fca2b4a33215c00f404013135568d9ef8431480442759047cc031'}
def write(p,x):
    with p.open('x',encoding='utf8') as f:f.write(canon(x))
def lyric_compare(cs):
    vals={c['provider']:c['value'] for c in cs};pairs=[]
    for a,b in itertools.combinations(sorted(vals),2):
        x,y=vals[a],vals[b];both=x['state']==y['state']=='TEXT'
        p=textnorm(x['text']) if x['state']=='TEXT' else '';q=textnorm(y['text']) if y['state']=='TEXT' else ''
        pairs.append(dict(providers=[a,b],both_text=both,normalized_text_equal=both and p==q,distance=distance(p,q) if both else None,state_pair=[x['state'],y['state']]))
    return dict(text_providers=sum(v['state']=='TEXT' for v in vals.values()),all_same_text=all(v['state']=='TEXT' for v in vals.values()) and len({textnorm(v['text']) for v in vals.values()})==1,any_text_agreement=any(p['normalized_text_equal'] for p in pairs),pairs=pairs)
def music_compare(cs):
    seq=[c['value']['intervals'] for c in cs]
    cuts=sorted({k for rows in seq for r in rows for k in (r['start_ms'],r['end_ms'])})
    counts=collections.Counter();pair_ms=collections.Counter();pair_covered=collections.Counter();states_ms=collections.Counter();spans=[]
    for a,b in zip(cuts,cuts[1:]):
        vals=[next(r for r in rows if r['start_ms']<=a<r['end_ms']) for rows in seq]
        labels=[r['label'] if r['state']=='TRIAD' else None for r in vals]
        non=[x for x in labels if x is not None]
        kind='ALL_SAME_TRIAD' if len(non)==len(seq) and len(set(non))==1 else 'ALL_ABSTAIN' if not non else 'DISAGREE_OR_PARTIAL'
        counts[kind]+=b-a
        for i,j in itertools.combinations(range(len(seq)),2):
            k='|'.join(sorted((cs[i]['provider'],cs[j]['provider'])))
            if labels[i] is not None and labels[j] is not None:
                pair_covered[k]+=b-a
                if labels[i]==labels[j]:pair_ms[k]+=b-a
        for c,r in zip(cs,vals):states_ms[c['provider']+':'+r['state']]+=b-a
        spans.append(dict(start_ms=a,end_ms=b,status=kind,labels=labels,states=[r['state'] for r in vals]))
    require(sum(counts.values())==20000,'time accounting')
    return dict(ms=dict(counts),pair_same_triad_ms=dict(pair_ms),pair_both_triad_ms=dict(pair_covered),provider_state_ms=dict(states_ms),providers=[c['provider'] for c in cs],spans=spans)
def workbench_triage(d):
    # Compatible with the accepted HTML; ALL_ABSTAIN denotes no triad label,
    # not agreement about silence, ambiguity, or out-of-vocabulary.
    names={'ALL_SAME_TRIAD':'SAME_TRIAD','ALL_ABSTAIN':'ALL_ABSTAIN','DISAGREE_OR_PARTIAL':'DISAGREE'}
    return dict(ms={names[k]:v for k,v in d['ms'].items()},spans=[dict(s,status=names[s['status']]) for s in d['spans']])
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ('root','scope','lyrics','music','web','out'):p.add_argument('--'+k,type=P,required=True)
    for k in ('scope-pin','lyrics-pin','music-pin','alias-pin'):p.add_argument('--'+k,required=True)
    a=p.parse_args();scope,rows,bindings=resolve_context(a.root,a.scope,a.scope_pin)
    alias=read_pinned(a.web/'alias-map.private.json',a.alias_pin)
    require(alias['scope_sha256']==a.scope_pin and alias['acceptedClaims']==0,'alias scope')
    require([x['unit'] for x in alias['units']]==scope['units'],'alias order')
    byname={x['filename']:x for x in alias['units']};require(len(byname)==32,'alias count')
    results={};notes={};models=set()
    for batch,pin in PINS.items():
        x=read_pinned(a.web/'results-intake-v1'/(batch+'-result.json'),pin)
        require(x['format']=='gemini-web-audio/1' and x['batch']==batch and isinstance(x['model_label'],str) and bool(x['model_label']),'batch identity')
        models.add(x['model_label']);expected={n for n,m in byname.items() if m['batch']==batch}
        require(len(x['units'])==8 and {u['filename'] for u in x['units']}==expected,'exact batch filenames')
        for u in x['units']:
            m=byname[u['filename']];key=m['unit'];require(key not in results and m['clip_sha256']==rows[key]['clip_sha256'],'exact original clip')
            require(u['status']=='ANALYZED' and isinstance(u['notes'],str) and len(u['notes'])<=20000,'actual return shape')
            results[key]={role:valid_value(role,u[role]) for role in ('lyrics','music')};notes[key]=dict(note=u['notes'],batch=batch,filename=u['filename'],raw_sha256=pin,model_label=x['model_label'])
    require(set(results)==set(scope['units']),'complete scope')
    require(a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'private fresh output');a.out.mkdir(mode=0o700)
    write(a.out/'web-notes.private.json',dict(format='gemini-web-notes/1',scope_sha256=a.scope_pin,notes=notes,audio_access='DECLARED_NOT_INDEPENDENTLY_ATTESTED',acceptedClaims=0))
    reports={};bundles=[]
    for role in ('lyrics','music'):
        pin=getattr(a,role+'_pin');b=read_pinned(getattr(a,role),pin);verify_bundle(b,role,scope,rows,a.scope_pin)
        stats=collections.Counter();details=[]
        for u in b['units']:
            k=u['unit'];n=notes[k]
            require(len(u['candidates'])==(2 if role=='lyrics' else 3) and len({c['provider'] for c in u['candidates']})==len(u['candidates']) and 'gemini-web' not in {c['provider'] for c in u['candidates']},'original provider set')
            u['candidates'].append(dict(provider='gemini-web',model=n['model_label'],run_id='web-'+n['batch'],input_sha256=n['raw_sha256'],value=results[k][role]))
            u['agreement']='AGREE' if len({norm(role,c['value']) for c in u['candidates']})==1 else 'DISAGREE'
            d=lyric_compare(u['candidates']) if role=='lyrics' else music_compare(u['candidates'])
            if role=='lyrics':
                stats['gemini_'+results[k][role]['state']]+=1
                stats['all_same_text']+=d['all_same_text'];stats['any_text_agreement']+=d['any_text_agreement']
                stats['gemini_no_singing_other_text']+=results[k][role]['state']=='NO_SINGING' and any(c['value']['state']=='TEXT' for c in u['candidates'] if c['provider']!='gemini-web')
                for x in d['pairs']:
                    prefix='|'.join(x['providers']);stats[prefix+'_both_text']+=x['both_text'];stats[prefix+'_equal_text']+=x['normalized_text_equal']
            else:
                stats.update(d['ms']);stats.update({'pair_same_triad_ms:'+k:v for k,v in d['pair_same_triad_ms'].items()});stats.update({'pair_both_triad_ms:'+k:v for k,v in d['pair_both_triad_ms'].items()});stats.update({'provider_state_ms:'+k:v for k,v in d['provider_state_ms'].items()})
                u['triage']=workbench_triage(d)
            details.append(dict(unit=k,**d))
        op=a.out/(role+'-bundle.private.json');write(op,b)
        reports[role]=dict(rows=sum(len(u['candidates']) for u in b['units']),bundle_sha256=sha(op),stats=dict(stats))
        write(a.out/(role+'-comparison.private.json'),dict(format='multi-provider-comparison/1',units=details,acceptedClaims=0))
        bundles.append((role,b,sha(op),details))
    dbpath=a.out/'candidates.private.sqlite'
    with sqlite3.connect(dbpath) as db:
        db.executescript("""CREATE TABLE observations(unit TEXT,content_sha TEXT,start_ms INTEGER,end_ms INTEGER,clip_sha256 TEXT,role TEXT,provider TEXT,model TEXT,run_id TEXT,input_sha256 TEXT,bundle_sha256 TEXT,value_json TEXT,agreement TEXT,level TEXT CHECK(level='CANDIDATE_OBSERVATION'),authority TEXT CHECK(authority='NOT_ADMITTED'),accepted_claims INTEGER CHECK(accepted_claims=0),PRIMARY KEY(unit,role,provider));
CREATE INDEX observations_content ON observations(content_sha,role,start_ms);
CREATE TABLE unit_triage(unit TEXT,role TEXT,diagnostic_json TEXT,PRIMARY KEY(unit,role));
CREATE TABLE web_notes(unit TEXT PRIMARY KEY,note TEXT,batch TEXT,raw_sha256 TEXT,audio_access TEXT);""")
        for role,b,pin,details in bundles:
            db.executemany('INSERT INTO unit_triage VALUES (?,?,?)',[(d['unit'],role,canon(d)) for d in details])
            for u in b['units']:
                s=bindings[u['unit']]
                for c in u['candidates']:
                    db.execute('INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(u['unit'],s['content_sha'],*s['interval_ms'],u['clip_sha256'],role,c['provider'],c['model'],c['run_id'],c['input_sha256'],pin,canon(c['value']),u['agreement'],'CANDIDATE_OBSERVATION','NOT_ADMITTED',0))
        db.executemany('INSERT INTO web_notes VALUES (?,?,?,?,?)',[(k,n['note'],n['batch'],n['raw_sha256'],'DECLARED_NOT_INDEPENDENTLY_ATTESTED') for k,n in notes.items()])
        counts=db.execute('SELECT role,count(*),count(DISTINCT unit),count(DISTINCT content_sha) FROM observations GROUP BY role ORDER BY role').fetchall()
        require(counts==[('lyrics',96,32,8),('music',128,32,8)] and db.execute('PRAGMA integrity_check').fetchone()[0]=='ok','index coverage')
        require(db.execute('SELECT count(*) FROM web_notes').fetchone()[0]==32 and db.execute('SELECT count(*) FROM unit_triage').fetchone()[0]==64,'diagnostic coverage')
        require(db.execute('SELECT sum(accepted_claims) FROM observations').fetchone()[0]==0,'no admission')
    result=dict(status='GEMINI_WEB_CANDIDATES_ONLY',reports=reports,observations=224,notes=32,triage_rows=64,sqlite_sha256=sha(dbpath),model_labels=sorted(models),audio_access='DECLARED_NOT_INDEPENDENTLY_ATTESTED',acceptedClaims=0)
    write(a.out/'result.private.json',result);print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
