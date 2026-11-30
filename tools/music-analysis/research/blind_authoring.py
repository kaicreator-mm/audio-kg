"""Private blind templates and structural validation only; cannot prove listening."""
import argparse,collections,hashlib,json,os,pathlib,re
from paired_contracts import check,digest,chord_time
from reference_metrics import normalize
P=pathlib.Path
LABELS=[r+':'+q for r in ('C','C#','D','D#','E','F','F#','G','G#','A','A#','B') for q in ('maj','min')]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_manifest(p,h):
    check(digest(h) and sha(p)==h,'manifest pin')
    x=json.loads(p.read_text())
    check(x['status']=='READY_FOR_QUALIFIED_BLIND_LISTENING_NOT_ANNOTATED' and 1<=len(x['units'])<=44,'scope')
    units={}
    for r in x['units']:
        check(digest(r['unit']) and r['filename']==r['unit']+'.wav' and digest(r['clip_sha256']) and r['duration_ms']==20000 and r['sample_rate']==48000 and r['channels'] in (1,2) and r['reference_status']=='UNANNOTATED' and r['unit'] not in units,'unit')
        units[r['unit']]=r['clip_sha256']
    return units
def template(units,manifest,role):
    check(role in ('lyrics','music'),'role')
    rows=[]
    for u,h in sorted(units.items()):
        row={'unit':u,'clip_sha256':h,'listened':False,'uncertain':False,'notes':''}
        if role=='lyrics':row.update(state='UNANNOTATED',text=None)
        else:row['intervals']=[{'start_ms':0,'end_ms':20000,'state':'UNANNOTATED','label':None}]
        rows.append(row)
    return {'format':'blind-reference-draft/1','role':role,'manifest_sha256':manifest,'author':{'identifier':None,'qualification':None,'independent_of_predictions':None},'units':rows}
def validate(x,units,manifest,role):
    check(set(x)=={'format','role','manifest_sha256','author','units'} and x['format']=='blind-reference-draft/1' and x['role']==role and x['manifest_sha256']==manifest,'draft binding')
    a=x['author'];check(set(a)=={'identifier','qualification','independent_of_predictions'},'author shape')
    check(isinstance(x['units'],list) and len(x['units'])==len(units),'unit set')
    seen=set();states=collections.Counter();needs_review=0;listened=0
    for r in x['units']:
        fields={'unit','clip_sha256','listened','uncertain','notes'}|({'state','text'} if role=='lyrics' else {'intervals'})
        check(set(r)==fields and r['unit'] in units and r['unit'] not in seen and r['clip_sha256']==units[r['unit']],'exact unit/clip')
        seen.add(r['unit']);check(type(r['listened']) is bool and type(r['uncertain']) is bool and isinstance(r['notes'],str) and len(r['notes'])<=4000,'attestation fields')
        if role=='lyrics':
            s,t=r['state'],r['text']
            check(s in ('TEXT','NO_SINGING','UNINTELLIGIBLE','MIXED_LANGUAGE','UNANNOTATED'),'state')
            check((isinstance(t,str) and 0<len(t)<=20000 and bool(normalize(t))) if s=='TEXT' else t=='' if s=='NO_SINGING' else t is None,'text state')
            annotated=s!='UNANNOTATED';states[s]+=1
        else:
            check(isinstance(r['intervals'],list) and 1<=len(r['intervals'])<=1000,'interval budget')
            # Use existing exact partition validator, not its computed metric.
            chord_time(r['intervals'],[{'start_ms':0,'end_ms':20000,'label':None}],20000,LABELS)
            annotated=any(i['state']!='UNANNOTATED' for i in r['intervals'])
            for i in r['intervals']:states[i['state']]+=i['end_ms']-i['start_ms']
        check(not annotated or r['listened'],'annotation without claimed listening')
        if r['listened']:listened+=1
        if annotated and (r['uncertain'] or (role=='lyrics' and r['state'] in ('UNINTELLIGIBLE','MIXED_LANGUAGE')) or (role=='music' and any(i['state']=='AMBIGUOUS' for i in r['intervals']))):needs_review+=1
    if listened:
        check(all(isinstance(a[k],str) and 0<len(a[k].strip())<=1000 for k in ('identifier','qualification')) and a['independent_of_predictions'] is True,'author declaration required')
    return {'status':'STRUCTURAL_CHECK_ONLY_NOT_REFERENCE_ADMISSION','role':role,'units':len(seen),'claimed_listened_units':listened,'state_counts_or_ms':dict(states),'needs_second_listener':needs_review,'reference_verified':False,'acceptedClaims':0}
def main():
    os.umask(0o077);p=argparse.ArgumentParser();p.add_argument('--manifest',type=P,required=True);p.add_argument('--sha256',required=True);p.add_argument('--role',choices=['lyrics','music'],required=True);p.add_argument('--create',type=P);p.add_argument('--validate',type=P);x=p.parse_args()
    check((x.create is None)!=(x.validate is None),'one operation')
    u=load_manifest(x.manifest,x.sha256)
    if x.create:
        check(x.create.parent.stat().st_mode&0o077==0 and not x.create.exists(),'private output')
        draft=template(u,x.sha256,x.role)
        with x.create.open('x') as f:json.dump(draft,f,ensure_ascii=False,indent=2)
        print(json.dumps(validate(draft,u,x.sha256,x.role)|{'draft_sha256':sha(x.create)},sort_keys=True))
    else:print(json.dumps(validate(json.loads(x.validate.read_text()),u,x.sha256,x.role),sort_keys=True))
if __name__=='__main__':main()
