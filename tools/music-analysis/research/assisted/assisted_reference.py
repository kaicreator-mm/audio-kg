"""Offline candidate aggregation and human-review structural validation. No model calls."""
import argparse, hashlib, json, os, pathlib, re, unicodedata
from collections import Counter
P=pathlib.Path
HEX=re.compile(r'[a-f0-9]{64}')
LYR={'TEXT','NO_SINGING','UNINTELLIGIBLE','MIXED_LANGUAGE','UNANNOTATED'}
MUSIC={'TRIAD','NO_CHORD','OUTSIDE_VOCAB','AMBIGUOUS','NOT_APPLICABLE','UNANNOTATED'}
LABELS={r+':'+q for r in 'C C# D D# E F F# G G# A A# B'.split() for q in ('maj','min')}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def digest(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(p.read_bytes())
def canon(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def ishash(s): return isinstance(s,str) and HEX.fullmatch(s) is not None
def valid_value(role,v):
    if role=='lyrics':
        require(set(v)=={'state','text'} and v['state'] in LYR,'lyrics shape')
        s,t=v['state'],v['text']
        require((isinstance(t,str) and 0<len(t.strip())<=20000) if s=='TEXT' else t=='' if s=='NO_SINGING' else t is None,'lyrics text')
    else:
        require(set(v)=={'intervals'} and isinstance(v['intervals'],list) and 1<=len(v['intervals'])<=1000,'music shape')
        pos=0
        for x in v['intervals']:
            require(set(x)=={'start_ms','end_ms','state','label'} and type(x['start_ms']) is int and type(x['end_ms']) is int and x['start_ms']==pos and pos<x['end_ms']<=20000,'partition')
            require(x['state'] in MUSIC and (x['label'] in LABELS if x['state']=='TRIAD' else x['label'] is None),'chord label')
            pos=x['end_ms']
        require(pos==20000,'incomplete partition')
    return v
def norm(role,v):
    if role=='lyrics' and v['state']=='TEXT':
        return canon({'state':'TEXT','text':' '.join(unicodedata.normalize('NFC',v['text']).split())})
    return canon(v)
def prepare(manifest_path,pin,scope_path,role,files):
    require(role in ('lyrics','music'),'role')
    raw=manifest_path.read_bytes()
    require(ishash(pin) and digest(raw)==pin,'manifest pin')
    m=json.loads(raw); scope=read(scope_path)
    require(m['status']=='READY_FOR_QUALIFIED_BLIND_LISTENING_NOT_ANNOTATED' and len(m['units'])==44,'parent scope')
    units={}
    for u in m['units']:
        require(ishash(u['unit']) and ishash(u['clip_sha256']) and u['filename']==u['unit']+'.wav' and u['duration_ms']==20000 and u['reference_status']=='UNANNOTATED' and u['unit'] not in units,'manifest row')
        units[u['unit']]=u
    require(scope['format']=='assisted-scope/1' and scope['manifest_sha256']==pin and len(scope['units'])==32 and len(set(scope['units']))==32 and set(scope['units'])<=units.keys(),'exact authorized 32 scope')
    allowed=set(scope['units']); rows={u:[] for u in scope['units']}; seen=set()
    for path in files:
        b=path.read_bytes(); x=json.loads(b)
        require(x['format']=='independent-candidate/1' and x['role']==role and x['manifest_sha256']==pin,'candidate binding')
        provider=x['provider']; model=x['model']; run=x['run_id']
        require(all(isinstance(z,str) and 0<len(z.strip())<=200 for z in (provider,model,run)),'provenance')
        require(provider not in seen,'one independent input per provider');seen.add(provider)
        for a in x['units']:
            u=a['unit'];require(u in allowed and a['clip_sha256']==units[u]['clip_sha256'],'out of scope or clip mismatch')
            require(not any(z['provider']==provider for z in rows[u]),'duplicate unit')
            rows[u].append(dict(provider=provider,model=model,run_id=run,input_sha256=digest(b),value=valid_value(role,a['value'])))
    out=[]
    for u in scope['units']:
        cs=rows[u]; counts=Counter(norm(role,c['value']) for c in cs)
        agreement='INSUFFICIENT' if len(cs)<2 else 'AGREE' if len(counts)==1 else 'DISAGREE'
        out.append(dict(unit=u,clip_sha256=units[u]['clip_sha256'],filename=units[u]['filename'],candidates=cs,agreement=agreement))
    return dict(format='assisted-bundle/1',role=role,manifest_sha256=pin,scope_sha256=digest(scope_path.read_bytes()),units=out,acceptedClaims=0)
def validate(bundle,bundle_sha,draft,author_draft=None,author_sha=None):
    require(draft['format']=='assisted-human/1' and draft['bundle_sha256']==bundle_sha and draft['role']==bundle['role'],'human binding')
    require(draft['mode'] in ('author','review') and draft['acceptedClaims']==0,'mode')
    for k in ('identifier','qualification'): require(isinstance(draft[k],str) and bool(draft[k].strip()),'identity')
    ids={u['unit']:u for u in bundle['units']};seen=set()
    if draft['mode']=='review':
        require(author_draft is not None and draft['author_sha256']==author_sha and author_draft['mode']=='author','review needs original author export')
        validate(bundle,bundle_sha,author_draft)
        require(author_draft['identifier'].strip()!=draft['identifier'].strip(),'separate reviewer')
        authored={r['unit']:r for r in author_draft['units']}
    else: require(draft.get('author_sha256') is None,'author binding')
    for r in draft['units']:
        u=r['unit']; require(u in ids and u not in seen and r['clip_sha256']==ids[u]['clip_sha256'],'human unit');seen.add(u)
        require(r['listened'] is True and type(r['uncertain']) is bool and isinstance(r['notes'],str),'attestation')
        valid_value(bundle['role'],r['value'])
        if draft['mode']=='review':
            require(u in authored and r['decision'] in ('CONFIRM','CORRECT','REJECT'),'review decision')
            if r['decision']=='CONFIRM': require(r['value']==authored[u]['value'],'confirmation must match author')
            if r['decision']=='CORRECT': require(r['value']!=authored[u]['value'],'correction must differ')
        else: require(r['decision']=='DRAFT','author decision')
    return {'status':'STRUCTURAL_ONLY_NOT_ADMITTED','rows':len(seen),'total':len(ids),'acceptedClaims':0}
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('prepare');a.add_argument('--manifest',type=P,required=True);a.add_argument('--pin',required=True);a.add_argument('--scope',type=P,required=True);a.add_argument('--role',choices=['lyrics','music'],required=True);a.add_argument('--candidate',type=P,action='append',default=[]);a.add_argument('--out',type=P,required=True)
    v=sub.add_parser('validate');v.add_argument('--bundle',type=P,required=True);v.add_argument('--draft',type=P,required=True);v.add_argument('--author',type=P)
    x=p.parse_args()
    if x.cmd=='prepare':
        require(x.out.parent.stat().st_mode&0o077==0,'private output directory required')
        y=prepare(x.manifest,x.pin,x.scope,x.role,x.candidate)
        with x.out.open('x',encoding='utf8') as f: json.dump(y,f,ensure_ascii=False,indent=2)
        print(json.dumps({'units':len(y['units']),'bundle_sha256':digest(x.out.read_bytes()),'agreement':dict(Counter(r['agreement'] for r in y['units'])),'acceptedClaims':0}))
    else:
        b=x.bundle.read_bytes(); a=x.author.read_bytes() if x.author else None
        print(json.dumps(validate(json.loads(b),digest(b),read(x.draft),json.loads(a) if a else None,digest(a) if a else None)))
if __name__=='__main__': main()
