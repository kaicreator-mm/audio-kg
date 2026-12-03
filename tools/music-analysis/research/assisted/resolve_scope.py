"""Resolve the exact #204/#214 development partition without revealing private identifiers."""
import argparse, collections, hashlib, json, os, pathlib, stat, tempfile
P=pathlib.Path
FREEZE='8fe57f0ecebc338d696bf4e71ffb9802d711dde18d421eb037aa472b29f6cafc'
MANIFEST='2b2a80e5d60713331a73ed8261e0f65a0e7321eb25e7e655e89895099e4b662d'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def read_pinned(p,pin):
    require(p.is_file() and not p.is_symlink() and not (p.stat().st_mode&0o077),'private regular file required')
    b=p.read_bytes();require(hashlib.sha256(b).hexdigest()==pin,'pinned input mismatch')
    return json.loads(b)
def resolve(mapping,manifest,manifest_sha):
    m={u['unit']:u for u in manifest['units']}
    require(manifest['status']=='READY_FOR_QUALIFIED_BLIND_LISTENING_NOT_ANNOTATED' and len(m)==len(manifest['units'])==44,'manifest scope')
    require(len(mapping)==44 and len({x['unit'] for x in mapping})==44 and set(m)=={x['unit'] for x in mapping},'mapping scope')
    groups=collections.defaultdict(list)
    for x in mapping:
        require(x['partition'] in ('development-a0','development-six','prospective-evaluation-three'),'partition')
        require(type(x['start_ms']) is int and type(x['end_ms']) is int and x['start_ms']>=0 and x['end_ms']-x['start_ms']==20000,'interval')
        require(m[x['unit']]['duration_ms']==20000 and m[x['unit']]['reference_status']=='UNANNOTATED','manifest reference')
        groups[x['content_sha']].append(x)
    counts=collections.Counter()
    for rows in groups.values():
        require(len(rows)==4 and len({x['partition'] for x in rows})==1 and len({(x['start_ms'],x['end_ms']) for x in rows})==4,'track grouping')
        counts[rows[0]['partition']]+=1
    require(counts=={'development-a0':2,'development-six':6,'prospective-evaluation-three':3},'cohort split')
    units=sorted(x['unit'] for x in mapping if x['partition']!='prospective-evaluation-three')
    require(len(units)==32,'development units')
    return dict(format='assisted-scope/1',manifest_sha256=manifest_sha,units=units)
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args()
    f=x.root/'operator/research-203/reference-freeze';b=x.root/'operator/reference-clips-204'
    r=read_pinned(f/'receipt.private.json',FREEZE)
    require(r['tracks']==11 and r['units']==44 and r['acceptedClaims']==0,'freeze receipt')
    mapping=read_pinned(f/'mapping.private.json',r['file_sha256']['mapping.private.json'])
    manifest=read_pinned(b/'blind-manifest.private.json',MANIFEST)
    scope=resolve(mapping,manifest,MANIFEST)
    require(x.out.parent.is_dir() and not (x.out.parent.stat().st_mode&0o077) and not x.out.exists(),'fresh private output')
    with x.out.open('x',encoding='utf8') as w:json.dump(scope,w,sort_keys=True,separators=(',',':'))
    print(json.dumps({'status':'EXACT_DEVELOPMENT_SCOPE_RESOLVED_NOT_ANNOTATED','development_tracks':8,'development_units':32,'blind_tracks':3,'blind_units':12,'scope_sha256':hashlib.sha256(x.out.read_bytes()).hexdigest(),'acceptedClaims':0}))
if __name__=='__main__':main()
