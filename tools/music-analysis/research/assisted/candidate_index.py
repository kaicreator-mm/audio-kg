"""Build private candidate-observation index from already accepted #235 bundles.

No new model calls, no human-reference inference, no independent CER, no
knowledge admission. The index is a research read model, not a new KG schema.
"""
import argparse,collections,json,os,pathlib,sqlite3
from assisted_reference import require,valid_value
from build_human_package import verify_bundle,sha,triage
from collect_human_returns import resolve_context
from resolve_scope import read_pinned
P=pathlib.Path
def rows_for(bundles,scope,bindings):
    for role,bundle,pin in bundles:
        for u in bundle['units']:
            s=bindings[u['unit']]
            for c in u['candidates']:
                v=valid_value(role,c['value'])
                yield (u['unit'],s['content_sha'],s['interval_ms'][0],s['interval_ms'][1],u['clip_sha256'],role,c['provider'],c['model'],c['run_id'],c['input_sha256'],pin,json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')),u['agreement'],'CANDIDATE_OBSERVATION','NOT_ADMITTED',0)
def build(out,bundles,scope,bindings):
    require(not out.exists(),'fresh index')
    with sqlite3.connect(out) as db:
        db.executescript("""CREATE TABLE observations(unit TEXT,content_sha TEXT,start_ms INTEGER,end_ms INTEGER,clip_sha256 TEXT,role TEXT,provider TEXT,model TEXT,run_id TEXT,input_sha256 TEXT,bundle_sha256 TEXT,value_json TEXT,agreement TEXT,level TEXT CHECK(level='CANDIDATE_OBSERVATION'),authority TEXT CHECK(authority='NOT_ADMITTED'),accepted_claims INTEGER CHECK(accepted_claims=0),PRIMARY KEY(unit,role,provider));
CREATE INDEX observation_content ON observations(content_sha,role,start_ms);
CREATE TABLE unit_triage(unit TEXT,role TEXT,diagnostic_json TEXT,PRIMARY KEY(unit,role));""")
        data=list(rows_for(bundles,scope,bindings))
        require(len(data)==160,'expected actual candidate count')
        db.executemany('INSERT INTO observations VALUES ('+','.join(['?']*16)+')',data)
        for role,bundle,pin in bundles:
            for u in bundle['units']:
                v=triage(u) if role=='lyrics' else u['triage']
                db.execute('INSERT INTO unit_triage VALUES (?,?,?)',(u['unit'],role,json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))))
        counts=db.execute('SELECT role,count(*),count(DISTINCT unit),count(DISTINCT content_sha) FROM observations GROUP BY role ORDER BY role').fetchall()
        require(counts==[('lyrics',64,32,8),('music',96,32,8)],'coverage')
        require(db.execute('SELECT count(*) FROM unit_triage').fetchone()[0]==64,'triage coverage')
        require(db.execute('SELECT sum(accepted_claims) FROM observations').fetchone()[0]==0,'no admitted facts')
        require(db.execute('PRAGMA integrity_check').fetchone()[0]=='ok','integrity')
    with sqlite3.connect(out.as_uri()+'?mode=ro',uri=True) as db:
        count=db.execute('SELECT count(*) FROM observations').fetchone()[0]
        require(count==160,'readback')
    return dict(observations=count,roles=[dict(role=x[0],observations=x[1],clips=x[2],songs=x[3]) for x in counts],triage_rows=64,acceptedClaims=0)
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ('root','scope','lyrics','music','out'):p.add_argument('--'+k,type=P,required=True)
    for k in ('scope-pin','lyrics-pin','music-pin'):p.add_argument('--'+k,required=True)
    a=p.parse_args();scope,rows,bindings=resolve_context(a.root,a.scope,a.scope_pin)
    bundles=[]
    for role in ('lyrics','music'):
        pin=getattr(a,role+'_pin');b=read_pinned(getattr(a,role),pin);verify_bundle(b,role,scope,rows,a.scope_pin);bundles.append((role,b,pin))
    require(a.out.parent.is_dir() and a.out.parent.stat().st_mode&0o077==0,'private output')
    result=build(a.out,bundles,scope,bindings)
    print(json.dumps(result|dict(status='CANDIDATE_INDEX_ONLY',sqlite_sha256=sha(a.out),blind_audio_read=0),sort_keys=True))
if __name__=='__main__':main()
