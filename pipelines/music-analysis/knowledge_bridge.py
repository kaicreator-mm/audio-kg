"""Read-only KG candidate interpretation. No external call or claim admission."""
import hashlib,json,pathlib
HERE=pathlib.Path(__file__).resolve().parent
BASE='7d4068980b750af2beaa97665219e2d950b3cc9e';TREE='cda3bac9c7b3ee9070dc7cfa610e7ce8f6b58338'

def validate(d):
    if d.get('format')!='audio-kg-music-context/1' or d.get('status')!='CANDIDATE_ONLY_NOT_ACCEPTED' or d.get('acceptedClaims')!=0 or d.get('kgBase')!=BASE or d.get('kgTree')!=TREE or d.get('validatedOwners')!=[f'K{i:02}' for i in range(1,20)]:raise ValueError('KG identity')
    p=d['policy'];c=d['claims'];required={'acoustic','harmony_structure','production','separation','arrangement','vocal_pitch','asr','association','association_my','corpus'}
    if set(p)!=required:raise ValueError('KG policies')
    seen=set();roots={i for s in p.values() for i in s['roots']}
    def walk(i):
        if i in seen:return
        r=c[i];seen.add(i)
        if r['status']!='CANDIDATE' or not all(isinstance(r[k],str) and r[k] for k in ('statement','condition','limits')) or not r['sources'] or any(s['rights']!='UNKNOWN_NO_IMPORT' for s in r['sources']):raise ValueError('claim boundary')
        if i in roots and sorted(v['direction']+'/'+v['polarity'] for v in r['cases'])!=['FORWARD/NEGATIVE','FORWARD/POSITIVE','REVERSE/NEGATIVE','REVERSE/POSITIVE']:raise ValueError('case coverage')
        for v in r['cases']:
            if v['role']!=('REJECTED_OR_UNSUPPORTED_NOT_FACT' if v['polarity']=='NEGATIVE' else 'SCOPED_POSITIVE_SYNTHETIC'):raise ValueError('case role')
        for j in r['requires']:walk(j)
    for i in roots:walk(i)
    if seen!=set(c):raise ValueError('closure drift')
    return d

def load(path=None):
    expected=HERE/'knowledge-context.json';p=pathlib.Path(path or expected)
    b=p.read_bytes()
    if b!=expected.read_bytes():raise ValueError('unapproved KG context')
    if len(b)>8*1024**2:raise ValueError('KG context bound')
    d=validate(json.loads(b));d['sha256']=hashlib.sha256(b).hexdigest();return d

def interpret(bundle,profile,measurements):
    # Policy is a conservative gate; it never turns candidate evidence into observation or verifies applicability.
    def collect(key,stage=None):
        p=bundle['policy'][key];refs=set()
        def walk(i):
            if i in refs:return
            refs.add(i)
            for j in bundle['claims'][i]['requires']:walk(j)
        for i in p['roots']:walk(i)
        return {'policy':key,'observation_stage':stage,'stage_identity':measurements[stage]['identity'] if stage else None,'guard':p['guard'],'applicability':'REQUIRES_INDEPENDENT_EVIDENCE','direct_refs':p['roots'],'required_refs':sorted(refs-set(p['roots'])),'claim_conditions':[{'ref':i,'condition':bundle['claims'][i]['condition'],'limits':bundle['claims'][i]['limits'],'negative_case_refs':[v['ref'] for v in bundle['claims'][i]['cases'] if v['polarity']=='NEGATIVE']} for i in sorted(refs)]}
    rules=[collect('corpus')]
    for stage in measurements:
        key='asr' if stage.startswith('asr_') else 'association' if stage.startswith('association_') else stage
        if key not in bundle['policy']:raise ValueError('unmapped measurement')
        rules.append(collect(key,stage))
        if key=='association' and profile['language']=='my':rules.append(collect('association_my',stage))
    # Explicit unknowns instead of guesses. Only measurement presence can be mechanically evaluated here.
    missing=[]
    if 'vocal_pitch' not in measurements:missing.append('VOCAL_PITCH_NOT_MEASURED')
    if not any(s.startswith('asr_') for s in measurements):missing.append('LYRICS_NOT_MEASURED')
    missing.extend(['NO_INDEPENDENT_REFERENCE','NO_FORCED_ALIGNMENT','CULTURE_AND_RIGHTS_UNVERIFIED'])
    return {'status':'CANDIDATE_KG_GUIDED_REVIEW_REQUIRED','kg_sha256':bundle['sha256'],'kg_base':bundle['kgBase'],'namespace':profile['namespace'],'language':profile['language'],'culture_declared':profile['culture'],'acceptedClaims':0,'review_rules':rules,'unresolved':missing,'prohibited_inference':['NO_AUTOMATIC_KNOWLEDGE_ADMISSION','NO_TRAINING_OR_PUBLIC_EXPORT_AUTHORIZATION']}


def preflight(bundle,profile,mode,asr):
    # Verify that each enabled analysis stage has an explicit scope/limitations contract.
    names={'corpus','acoustic','harmony_structure','production'}
    if mode=='gpu':
        names.update(('separation','arrangement','vocal_pitch'))
        if asr:
            names.update(('asr','association'))
            if profile['language']=='my':names.add('association_my')
    for name in names:
        p=bundle['policy'].get(name)
        if not p or not p['roots'] or not p['guard']:raise ValueError('knowledge scope missing')
    return sorted(names)
