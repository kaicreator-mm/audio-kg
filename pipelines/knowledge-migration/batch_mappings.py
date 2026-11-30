"""Explicit typed candidate rows for admitted subsequent waves.
Keeps W1 unchanged; compiled output follows its review-only target contract.
"""
import pathlib,re
import target_contracts as tc
HERE=pathlib.Path(__file__).resolve().parent
OWNERS=('K10','K11','K12','K15')
CATEGORIES={'S':'DOMAIN_SCOPE','P':'REPRESENTATION_OR_NUMERIC_PREMISE','R':'SOURCE_PROVENANCE','V':'INDEPENDENT_REFERENCE','I':'TASK_INTENT','A':'AUTHORITY'}
def need(ok,msg):tc.need(ok,msg)
def items(value):
    a=value.split(',');need(a and len(set(a))==len(a) and all(tc.token(x) for x in a),'invalid row tokens');return a
def read(root=HERE,owners=OWNERS,*,wave="w23",base_registry=None):
    wave_owners={'w23':OWNERS,'w4':('K01',),'w5':('K02','K03'),'w6':('K04','K05'),'w8':('K08','K09'),'w7':('K06','K07'),'w9':('K14','K17'),'w10':('K18','K19')}
    patterns={'w23':r'K(?:10|11|12|15)-CL-[A-Z]{2}[0-9]{2}@1','w4':r'K01-CL-[0-9]{2}-[0-9]{2}-[0-9]{2}@1','w5':r'(?:K02-CL-CO-[0-9]{2}|K03-CL-AR[0-9]{2})@1','w6':r'(?:K04-CL-PF[0-9]{2}|K05-CL-VS[0-9]{2})@1','w8':r'(?:K08-CL-DA[0-9]{2}|K09-CL-MP[0-9]{2})@1','w7':r'(?:K06-CL-VT[0-9]{2}|K07-CL-AC[0-9]{2})@1','w9':r'(?:K14-CL-ED[0-9]{2}|K17-CL-MC[0-9]{2})@1','w10':r'(?:K18-CL-SD[0-9]{2}|K19-CL-LS[0-9]{2})@1'}
    need(wave in wave_owners and set(owners)<=set(wave_owners[wave]),'batch wave scope')
    root=pathlib.Path(root)
    registry=dict(base_registry) if base_registry is not None else tc.registry();extra=tc.registry(root/(wave+'-concepts.tsv'))
    need(not set(extra)&set(registry),'concept definition collision');registry.update(extra)
    uses=tc.authority_registry(root/(wave+'-authority.tsv'))
    notes={}
    for line in (root/(wave+'-scope-notes.tsv')).read_text().splitlines():
        if not line or line.startswith('#'):continue
        ref,name,note=line.split('|');need((ref,name) not in notes and tc.token(name) and len(note.strip())>=20,'scope note')
        notes[ref,name]=note
    result={}
    for line in (root/(wave+'-mappings.tsv')).read_text().splitlines():
        if not line or line.startswith('#'):continue
        i,role,scope,tags,target,inventory,variants=line.split('|')
        owner=i[:3];need(owner in wave_owners[wave],'unexpected owner')
        if owner not in owners:continue
        need(re.fullmatch(patterns[wave],i) is not None and i not in result and role in ('METHOD','DECISION','REPORTED_RESEARCH') and scope in ('GENERAL_METHOD','LANGUAGE_TASK','SPECIFIC_STUDY','MIXED_COMPARATIVE'),'mapping identity')
        concepts=items(tags);need(set(concepts)<=set(registry) and tc.token(target),'unregistered concept or target')
        inputs=items(inventory)
        cats={'source_locator':'SOURCE_PROVENANCE','source_quality':'SOURCE_PROVENANCE'}
        specs={'source_provenance':{'kind':'SOURCE','required_conditions':['source_locator','source_quality'],'requested_use':None}}
        facets=[]
        for part in variants.split(';'):
            name,body=part.split('=');kind,raw=body.split(':',1)
            need(tc.token(name) and name not in specs and kind in tc.KINDS,'variant identity')
            pairs=[x.split('.',1) for x in raw.split(',')]
            need(all(len(x)==2 and x[0] in CATEGORIES and tc.token(x[1]) for x in pairs),'typed condition')
            required=set()
            for cat,key in pairs:
                category=CATEGORIES[cat]
                need(key not in required and key not in tc.AUTH_SCOPE and (key not in cats or cats[key]==category),'cross-category condition conflict: '+i+' '+key)
                cats[key]=category;required.add(key)
            need(required,'empty target requirements')
            if kind=='SOURCE':
                need(all(cats[k] in ('SOURCE_PROVENANCE','DOMAIN_SCOPE','REPRESENTATION_OR_NUMERIC_PREMISE') for k in required),'source conflates evidence/authority')
                required.update(('source_locator','source_quality'))
            elif kind=='AUTHORITY':
                use=uses.get((i,name));need(use is not None,'authority use unregistered: '+i+' '+name)
                need({k for k in required if cats[k]=='AUTHORITY'}==set(use['permissions'])|set(use['shared_constraints']) and not any(cats[k]=='TASK_INTENT' for k in required),'authority use/permission mismatch')
                for k in tc.AUTH_SCOPE:cats[k]='AUTHORITY_SCOPE'
                required.update(tc.AUTH_SCOPE)
            elif kind=='INTENT':
                need(any(cats[k]=='TASK_INTENT' for k in required) and not any(cats[k]=='AUTHORITY' for k in required),'intent contract')
            else:
                need(not any(cats[k] in ('AUTHORITY','TASK_INTENT','AUTHORITY_SCOPE') for k in required),'ordinary target authority leak')
            if kind=='VERIFY':need(any(cats[k]=='INDEPENDENT_REFERENCE' for k in required),'verification requires independent evidence')
            if kind=='PREMISE':need(any(cats[k]=='REPRESENTATION_OR_NUMERIC_PREMISE' for k in required),'premise requires representation')
            specs[name]={'kind':kind,'required_conditions':sorted(required),'requested_use':name if kind=='AUTHORITY' else None}
            if kind=='AUTHORITY':specs[name]['use_contract']=dict(use)
            if (i,name) in notes:specs[name]['scope_and_interpretation_note']=notes[i,name]
            facets.append(name)
        need(len(facets)>=2 and {n for (r,n) in uses if r==i}=={n for n,v in specs.items() if v['kind']=='AUTHORITY'},'variant/use coverage')
        cond=[]
        for k,cat in sorted(cats.items()):
            row={'kind':k,'category':cat,'phase':tc.PHASES[cat],'state':'UNKNOWN','implementation':'EXTERNAL_OR_UNIMPLEMENTED','required_for':sorted(n for n,v in specs.items() if k in v['required_conditions'])}
            need(row['required_for'],'condition not selected')
            if cat=='REPRESENTATION_OR_NUMERIC_PREMISE':
                # Explicitly named premise, not proof of empirical observations.
                row.update(premise_kind='NUMERIC' if k.startswith(('positive_','nonnegative_','finite_','numeric_')) else 'NORMATIVE' if k.startswith(('standard_','protocol_','declared_')) else 'REPRESENTATION',premise_definition=k.replace('_',' ')+' under the selected target contract; external/unimplemented, not an independent observation.')
            if cat=='SOURCE_PROVENANCE':row['evidence_boundary']='CITED_RECORD_SCOPE_ONLY_NOT_INDEPENDENT_OBSERVATION'
            if cat=='AUTHORITY_SCOPE':row['evidence_boundary']='USE_SPECIFIC_SUBJECT_MATERIAL_OPERATOR_TIME_SCOPE_REQUIRED'
            cond.append(row)
        result[i]={'mapping_origin':wave.upper()+'_PROPOSED','role':role,'concepts':concepts,'scope':{'kind':scope,'languages':['my','zh','en','ja'],'usage':'COMPARATIVE_REFERENCE_ONLY' if role=='REPORTED_RESEARCH' or scope not in ('GENERAL_METHOD','LANGUAGE_TASK') else 'REVIEW_GUIDANCE_ONLY','declared_context_not_verified':True},'candidate_inputs':inputs,'candidate_proxies':[],'verification_target':target,'conditions':cond,'target_variants':specs,'split_proposal':facets,'split_status':'PROPOSED_EXPERT_REVIEW','symbolic_operation':None,'execution':'UNIMPLEMENTED_REVIEW_ONLY','acceptedClaims':0}
    need(all(ref in result for ref,_ in uses if ref[:3] in owners),'authority registry claim coverage')
    need(all(ref in result and name in result[ref]['target_variants'] for ref,name in notes if ref[:3] in owners),'scope note target coverage')
    need(len({r['verification_target'] for r in result.values()})==len(result),'duplicate target')
    return result,registry
