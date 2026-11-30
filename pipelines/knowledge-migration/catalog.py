"""G05 candidate mapping catalog. Read-only, no runtime dispatch or fact admission."""
import argparse,collections,hashlib,json,pathlib,re,sys,unicodedata
import target_contracts as tc
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OWNERS=('K13','K16')
LANGS=('my','zh','en','ja')
BASE='7d4068980b750af2beaa97665219e2d950b3cc9e'
TREE='cda3bac9c7b3ee9070dc7cfa610e7ce8f6b58338'
PILOT_SHA='393d18458d389c9b246e64d279051357015080318d40b58b23460ecbf84d8ec4'
PINS={
 'queries/integration/coverage.json':'107d19111f0582fdda7bfae90accea4c141330a7b7f1d33027eb29324c2a3d31',
 'queries/integration/controller-input.json':'310b1be2c18b8d9e97eed87edc969d8b7c075e7077fdc3b1ff3c200d58437903',
 'pipelines/music-analysis/knowledge-consumption-overlay.json':PILOT_SHA,
}
SCOPES={'MYANMAR_SCRIPT','MYANMAR_HISTORICAL','MYANMAR_SPEECH','MYANMAR_CONTEXT','WESTERN_CATALOG','WESTERN_PHILOSOPHY','SPECIFIC_STUDY','MIXED_COMPARATIVE','GENERAL_METHOD','LANGUAGE_TASK'}
CONTEXTS=SCOPES-{'GENERAL_METHOD','LANGUAGE_TASK','MIXED_COMPARATIVE'}|{'UNSPECIFIED'}
ROLES={'METHOD','DECISION','REPORTED_RESEARCH'}
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(x):return sha(canonical(x).encode())
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def ref(r):return r['id']+'@'+str(r['revision'])
def pinned(root,path):
    data=(root/path).read_bytes();need(sha(data)==PINS[path],'frozen input drift: '+path);return json.loads(data)
def tokens(s,sep=','):
    if s=='NONE':return []
    a=s.split(sep);need(all(re.fullmatch('[a-z][a-z0-9_]*',x) for x in a) and len(set(a))==len(a),'invalid typed tokens');return a
def text_view(value):
    parts=re.split(r'([；;])',value);dictionary=[];positions=[]
    for part in parts:
        if part not in dictionary:dictionary.append(part)
        positions.append(dictionary.index(part))
    return {'dictionary':dictionary,'positions':positions,'sha256':sha(value.encode())}
def restore(view):
    value=''.join(view['dictionary'][i] for i in view['positions'])
    need(sha(value.encode())==view['sha256'],'source text drift')
    return value
def read_mappings(path):
    result={};registry=tc.registry();variants=tc.variant_rows();uses=tc.authority_registry()
    for line in path.read_text().splitlines():
        if not line or line.startswith('#'):continue
        i,role,scope,concepts,target,inputs,scopes,refs,authority,proxy,splits=line.split('|')
        need(i not in result and role in ROLES and scope in SCOPES and len(tokens(target))==1,'mapping identity')
        cs=tokens(concepts);ins=tokens(inputs);sc=tokens(scopes);rs=tokens(refs);auth=tokens(authority);proxies=tokens(proxy)
        need(cs and ins and sc and rs and not proxies,'mapping requirements/unsupported producer')
        split=tokens(splits,';')
        need(bool(split),'nonempty proposed split required')
        need(set(cs)<=set(registry),'unregistered controlled concept')
        need(i in variants,'missing target variant row')
        conditions,specs=tc.contract(i,sc,rs,auth,variants[i],uses)
        result[i]={'mapping_origin':'W1_PROPOSED','role':role,'concepts':cs,
          'scope':{'kind':scope,'languages': ['my'] if scope in ('MYANMAR_SPEECH','MYANMAR_HISTORICAL') else list(LANGS),
                   'usage':'COMPARATIVE_REFERENCE_ONLY' if role=='REPORTED_RESEARCH' or scope not in ('GENERAL_METHOD','LANGUAGE_TASK') else 'REVIEW_GUIDANCE_ONLY',
                   'declared_context_not_verified':True},
          'candidate_inputs':ins,'candidate_proxies':proxies,'verification_target':target,'conditions':conditions,'target_variants':specs,
          'split_proposal':split,'split_status':'PROPOSED_EXPERT_REVIEW','symbolic_operation':None,'execution':'UNIMPLEMENTED_REVIEW_ONLY','acceptedClaims':0}
    need(set(result)==set(variants),'variant row coverage')
    need(all(ref in result for ref,_ in uses),'authority registry claim coverage')
    need(len({v['verification_target'] for v in result.values()})==len(result),'duplicate verification target')
    return result
def build(root=ROOT,mappings_path=None,additional_owners=()):
    root=pathlib.Path(root);idx=pinned(root,'queries/integration/controller-input.json');cov=pinned(root,'queries/integration/coverage.json');pilot=pinned(root,'pipelines/music-analysis/knowledge-consumption-overlay.json')
    need((cov['base'],cov['tree'])==(BASE,TREE) and len(idx['entries'])==len(cov['modules'])==19,'source inventory')
    mod={m['owner']:m for m in cov['modules']};rec={};owners={};edges=[];bindings=[];packids={}
    for item in idx['entries']:
        mb=(root/item['manifest']).read_bytes();pb=(root/item['pack']).read_bytes();m=json.loads(mb);p=json.loads(pb);owner=p['owner'];c=mod[owner]
        need(owner not in packids and blob(mb)==item['manifestBlob']==c['manifestBlob'] and blob(pb)==m['packBlob']==c['packBlob'],'pack drift')
        packids[owner]={'packBlob':blob(pb),'manifestBlob':blob(mb)}
        for r in p['records']:
            i=ref(r);need(i not in rec,'duplicate record');rec[i]=r;owners[i]=owner
        edges+=p['edges'];bindings+=p['bindings']
    need(len(packids)==19 and sum(r['type']=='Claim' for r in rec.values())==1024,'source scope')
    need(len({e['id'] for e in edges})==len(edges) and len({b['id'] for b in bindings})==len(bindings),'duplicate relation')
    need(all(e['from'] in rec and e['to'] in rec and e['condition'] in rec for e in edges),'dangling edge')
    need(all(b['view'] in rec and b['claim'] in rec and b['condition'] in rec for b in bindings),'dangling binding')
    all_owners=tuple(sorted(set(OWNERS)|set(additional_owners))) if additional_owners else OWNERS
    selected={i for i,r in rec.items() if r['type']=='Claim' and owners[i] in all_owners}
    reuse=selected&set(pilot['claims']);new=read_mappings(mappings_path or root/'pipelines/knowledge-migration/w1-mappings.tsv')
    w1={i for i in selected if owners[i] in OWNERS}
    need(len(w1)==62 and len(w1&set(pilot['claims']))==7 and set(new)==w1-set(pilot['claims']),'W1 mapping coverage')
    registry=tc.registry()
    if additional_owners:
        import batch_mappings as bm
        need(set(additional_owners)<=set(bm.OWNERS)|{'K01','K02','K03','K04','K05','K06','K07','K08','K09','K14','K17','K18','K19'},'batch scope')
        additions,registry=bm.read(root/'pipelines/knowledge-migration',tuple(o for o in additional_owners if o in bm.OWNERS))
        if 'K01' in additional_owners:
            w4,registry=bm.read(root/'pipelines/knowledge-migration',('K01',),wave='w4',base_registry=registry)
            need(not set(w4)&set(additions),'duplicate wave claim');additions.update(w4)
        if set(additional_owners)&{'K02','K03'}:
            need('K01' in additional_owners,'W5 requires cumulative W4')
            w5,registry=bm.read(root/'pipelines/knowledge-migration',tuple(o for o in additional_owners if o in ('K02','K03')),wave='w5',base_registry=registry)
            need(not set(w5)&set(additions),'duplicate wave claim');additions.update(w5)
        if set(additional_owners)&{'K04','K05'}:
            need({'K01','K02','K03'}<=set(additional_owners),'W6 requires cumulative W5')
            w6,registry=bm.read(root/'pipelines/knowledge-migration',tuple(o for o in additional_owners if o in ('K04','K05')),wave='w6',base_registry=registry)
            need(not set(w6)&set(additions),'duplicate wave claim');additions.update(w6)
        if set(additional_owners)&{'K08','K09'}:
            need(set(bm.OWNERS)|{'K01','K02','K03','K04','K05'}<=set(additional_owners),'W8 requires cumulative W6')
            w8,registry=bm.read(root/'pipelines/knowledge-migration',tuple(o for o in additional_owners if o in ('K08','K09')),wave='w8',base_registry=registry)
            need(not set(w8)&set(additions),'duplicate wave claim');additions.update(w8)
        if set(additional_owners)&{'K06','K07'}:
            need(set(bm.OWNERS)|{'K01','K02','K03','K04','K05','K08','K09'}<=set(additional_owners),'W7 requires cumulative W8')
            w7,registry=bm.read(root/'pipelines/knowledge-migration',tuple(o for o in additional_owners if o in ('K06','K07')),wave='w7',base_registry=registry)
            need(not set(w7)&set(additions),'duplicate wave claim');additions.update(w7)
        if set(additional_owners)&{'K14','K17'}:
            need(set(bm.OWNERS)|{'K01','K02','K03','K04','K05','K06','K07','K08','K09'}<=set(additional_owners),'W9 requires cumulative W7')
            w9,registry=bm.read(root/'pipelines/knowledge-migration',tuple(o for o in additional_owners if o in ('K14','K17')),wave='w9',base_registry=registry)
            need(not set(w9)&set(additions),'duplicate wave claim');additions.update(w9)
        if set(additional_owners)&{'K18','K19'}:
            need(set(bm.OWNERS)|{'K01','K02','K03','K04','K05','K06','K07','K08','K09','K14','K17'}<=set(additional_owners),'W10 requires cumulative W9')
            w10,registry=bm.read(root/'pipelines/knowledge-migration',tuple(o for o in additional_owners if o in ('K18','K19')),wave='w10',base_registry=registry)
            need(not set(w10)&set(additions),'duplicate wave claim');additions.update(w10)
        need(not set(additions)&set(new),'duplicate wave claim');new.update(additions)
    need(set(new)==selected-reuse,'cumulative mapping coverage')
    target_ids={i:c['semantic']['goal_contract']['verification_target'] for i,c in pilot['claims'].items()}
    target_ids.update({i:m['verification_target'] for i,m in new.items()})
    need(len(set(target_ids.values()))==len(target_ids),'duplicate cumulative verification target')
    # Preserve all frozen selected-owner records, plus all external references to
    # those records and their source locators. Never reinterpret edge semantics.
    owned={i for i in rec if owners[i] in all_owners}
    relevant_edges=[e for e in edges if e['from'] in owned or e['to'] in owned]
    relevant_bindings=[b for b in bindings if b['view'] in owned or b['claim'] in selected]
    required={i:sorted(e['to'] for e in edges if e['type']=='requires' and e['from']==i) for i,r in rec.items() if r['type']=='Claim'}
    closure=set();active=set()
    def visit(i):
        need(i not in active,'required cycle')
        if i in closure:return
        need(i in required,'required target not claim')
        active.add(i)
        for j in required[i]:visit(j)
        active.remove(i);closure.add(i)
    for i in sorted(selected):visit(i)
    raw=set(owned)|closure
    for e in relevant_edges:raw.update((e['from'],e['to'],e['condition']))
    for b in relevant_bindings:raw.update((b['view'],b['claim'],b['condition']))
    groups={i:r for i,r in rec.items() if r['type']=='CaseGroup' and r['claim'] in selected}
    views={i:r for i,r in rec.items() if r['type']=='CaseView' and r['group'] in groups}
    view_bindings=[b for b in bindings if b['view'] in views]
    # K01 has 147 frozen groups for 132 claims; retain every group.
    expected_extra=15 if 'K01' in additional_owners else 0
    need(len(groups)==len(selected)+expected_extra and len(views)==4*len(groups),'case coverage')
    group_sizes=collections.Counter(g['claim'] for g in groups.values())
    view_sizes=collections.Counter(v['group'] for v in views.values())
    need(set(group_sizes)==selected and set(view_sizes)==set(groups) and all(n==4 for n in view_sizes.values()),'case group coverage')
    need(sum(n==2 for n in group_sizes.values())==expected_extra and all(n==1 or (n==2 and i.startswith('K01-')) for i,n in group_sizes.items()),'case group cardinality')
    if not additional_owners:need(len(view_bindings)==324,'W1 binding coverage')
    claimmap={}
    for i in sorted(selected):
        c=rec[i];need(c['status']=='CANDIDATE','claim status');ctx=rec[c['context']];raw.add(c['context'])
        out=[e for e in edges if e['from']==i]
        ev=[rec[e['to']] for e in out if e['type']=='supported_by'];need(ev and all(r['type']=='Evidence' for r in ev),'evidence')
        src=sorted({s for e in ev for s in e['sources']});need(all(rec[s]['type']=='Source' and rec[s]['rights']=='UNKNOWN_NO_IMPORT' and all(k in rec[s] for k in ('grade','version','uri','locator','anchor')) for s in src),'source boundary')
        raw.update(src);raw.update(ref(e) for e in ev)
        gs=[j for j,g in groups.items() if g['claim']==i];vs=sorted(j for j,v in views.items() if v['group'] in gs)
        need(len(gs)==group_sizes[i] and len(vs)==4*len(gs),'case view cardinality')
        for v in vs:
            need(views[v]['evidenceKind']=='SYNTHETIC_EXPECTED_NOT_OBSERVED','case evidence')
            bs=[b for b in view_bindings if b['view']==v and b['role']=='PRIMARY_TARGET']
            need(len(bs)==1 and bs[0]['claim']==i,'case primary binding')
        if i in reuse:
            pc=pilot['claims'][i];need(pc['claim']==c and pc['context']==ctx and pc['requires']==required[i],'pilot drift')
            mapping={'mapping_origin':'R10_PILOT_EXACT','pilot_sha256':PILOT_SHA,'pilot_ref':i,'scope':pc['scope'],'semantic':pc['semantic'],'annotation':pc['annotation'],'execution':'REVIEW_ONLY_IN_W1'}
        else:
            fields={'statement':c['statement'],'condition':ctx['condition'],'limits':c['limits']}
            mapping=new[i]|{'original_kind':c['kind'],'source_views':{k:text_view(v) for k,v in fields.items()},
              'exact_repeat_flags':{k:sorted({x for x in re.split(r'[；;]',v) if len(x.strip())>=12 and re.split(r'[；;]',v).count(x)>1}) for k,v in fields.items()},
              'evidence_admission':'NONE','source_text_unchanged':True}
        claimmap[i]={'claim_ref':i,'context_ref':c['context'],'source_refs':src,'evidence_refs':[ref(e) for e in ev],
          'requires':required[i],'outgoing_edge_ids':[e['id'] for e in out],'case_group_refs':gs,'case_view_refs':vs,
          'case_binding_ids':[b['id'] for b in view_bindings if b['view'] in vs],'mapping':mapping}
    need(all(set(concepts(r['mapping']))<=set(registry) for r in claimmap.values()),'unregistered cumulative concept')
    for i in closure:
        raw.add(rec[i]['context'])
        for e in edges:
            if e['from']==i and e['type']=='supported_by':
                raw.update((e['to'],e['condition']))
    # Source locators belonging to externally referenced Evidence records are also
    # retained; external records are not automatically migrated or approved.
    for i in list(raw):
        r=rec[i]
        if r['type']=='Evidence':raw.update(r['sources'])
    external={i:('R10_PILOT_EXACT' if i in pilot['claims'] else 'UNMIGRATED_REQUIRED') for i in sorted(closure-selected)}
    dep_nodes={i:{'requires':required[i],'mapping':claimmap[i]['mapping'] if i in claimmap else {'mapping_origin':'R10_PILOT_EXACT','scope':pilot['claims'][i]['scope']} if i in pilot['claims'] else None} for i in sorted(closure)}
    # Preserve complete requires edge records even for cross-domain closure.
    dep_edges=[e for e in edges if e['type']=='requires' and e['from'] in closure]
    raw.update(e['condition'] for e in dep_edges)
    return {'format':'audio-kg-g05-candidate-catalog/2','status':'CANDIDATE_MAPPING_REVIEW_REQUIRED','acceptedClaims':0,
        'base':BASE,'tree':TREE,'owners':list(all_owners),'packids':packids,'pilot_sha256':PILOT_SHA,'claims':claimmap,
        'records':{i:rec[i] for i in sorted(raw)},'edges':relevant_edges,'bindings':relevant_bindings,
        'required_closure':dep_nodes,'required_edges':dep_edges,'closure_support_edges':[e for e in edges if e['from'] in closure and e['type']=='supported_by'],'external_required_mappings':external,
        'concept_registry':registry,'source_claim_count':1024,'dispatch_authorized':False,'rights_authorized':False}
def concepts(mapping):
    return mapping['semantic']['concepts'] if mapping['mapping_origin']=='R10_PILOT_EXACT' else mapping['concepts']
def scope_status(mapping,language,contexts):
    if mapping is None:return 'UNMIGRATED_REQUIRED'
    s=mapping['scope']
    if language not in s['languages']:return 'NOT_APPLICABLE'
    if mapping['mapping_origin']=='R10_PILOT_EXACT':
        if s.get('tradition') and not contexts.intersection({'MYANMAR_HISTORICAL','MYANMAR_CONTEXT'}):return 'SCOPE_CONTEXT_REQUIRED'
        if s.get('vocal_mode')=='speech' and 'MYANMAR_SPEECH' not in contexts:return 'SCOPE_CONTEXT_REQUIRED'
        if s.get('vocal_mode')=='singing' and not contexts.intersection({'MYANMAR_HISTORICAL','MYANMAR_CONTEXT'}):return 'SCOPE_CONTEXT_REQUIRED'
    else:
        kind=s['kind']
        if kind in CONTEXTS-{'UNSPECIFIED'} and kind not in contexts:return 'SCOPE_CONTEXT_REQUIRED'
    return 'INSUFFICIENT_EVIDENCE'
def query(catalog,requested,language,context='UNSPECIFIED',match='all'):
    ctx=[context] if isinstance(context,str) else context
    need(language in LANGS and isinstance(ctx,list) and 1<=len(ctx)<=len(CONTEXTS) and all(isinstance(x,str) and x in CONTEXTS for x in ctx) and len(set(ctx))==len(ctx) and ('UNSPECIFIED' not in ctx or len(ctx)==1) and match in ('all','any'),'query context')
    contexts=set(ctx)
    need(isinstance(requested,list) and 1<=len(requested)<=4 and all(isinstance(x,str) and len(x)<=80 for x in requested),'query bounds')
    wanted={unicodedata.normalize('NFKC',x).strip().casefold() for x in requested}
    known=set(catalog['concept_registry'])
    need(wanted<=known and '' not in wanted,'unknown controlled concept')
    roots=sorted(i for i,c in catalog['claims'].items() if (wanted<=set(concepts(c['mapping'])) if match=='all' else bool(wanted&set(concepts(c['mapping'])))))
    nodes=catalog['required_closure'];states={};active=set()
    def resolve(i):
        need(i not in active,'cycle')
        if i in states:return states[i]
        need(i in nodes,'unresolved required edge');active.add(i);n=nodes[i]
        deps={j:resolve(j) for j in n['requires']};own=scope_status(n['mapping'],language,contexts)
        state=own
        if own=='NOT_APPLICABLE' or 'NOT_APPLICABLE' in deps.values():state='NOT_APPLICABLE'
        elif own=='UNMIGRATED_REQUIRED' or any(v in ('UNMIGRATED_REQUIRED','BLOCKED_DEPENDENCY_MAPPING') for v in deps.values()):state='BLOCKED_DEPENDENCY_MAPPING'
        elif own=='SCOPE_CONTEXT_REQUIRED' or 'SCOPE_CONTEXT_REQUIRED' in deps.values():state='SCOPE_CONTEXT_REQUIRED'
        active.remove(i);states[i]=state;return state
    for i in roots:resolve(i)
    # Only mapped, scope-compatible roots appear as review candidates. The
    # diagnostic graph is not a set of usable premises.
    return {'status':'CANDIDATE_REVIEW_ONLY','language':language,'declared_contexts':sorted(contexts),'context_verified':False,
        'concepts':sorted(wanted),'matched_roots':roots,'review_roots':[i for i in roots if states[i]=='INSUFFICIENT_EVIDENCE'],
        'root_states':{i:states[i] for i in roots},'dependency_states':states,
        'acceptedClaims':0,'dispatch_authorized':False,'rights_authorized':False}
def describe(catalog,i,variant=None):
    need(i in catalog['claims'],'claim outside migrated owners')
    row=catalog['claims'][i];m=row['mapping'];pilot=m['mapping_origin']=='R10_PILOT_EXACT'
    spec=m['semantic']['goal_contract'] if pilot else m
    inputs=m['semantic']['candidate_inputs'] if pilot else m['candidate_inputs']
    return {'claim_ref':i,'claim':catalog['records'][i],'context':catalog['records'][row['context_ref']],
        'mapping':m,'source_records':[catalog['records'][j] for j in row['source_refs']],
        'evidence_records':[catalog['records'][j] for j in row['evidence_refs']],
        'case_view_refs':row['case_view_refs'],'case_binding_ids':row['case_binding_ids'],
        'selected_target':tc.evaluate(m,variant) if variant is not None else None,'candidate_inputs_scope':'CLAIM_LEVEL_INVENTORY_NOT_VARIANT_REQUIRED_INPUTS','goal':spec['verification_target'],'candidate_inputs':[{'kind':k,'state':'UNMEASURED_OR_UNAVAILABLE'} for k in inputs],
        'conditions':spec['conditions'],'scope':m['scope'],'required_claim_refs':row['requires'],
        'route':'EXTERNAL_OR_UNIMPLEMENTED_REVIEW_ONLY','acceptedClaims':0,'dispatch_authorized':False,'rights_authorized':False}
def summary(c):
    return {'format':c['format'],'status':c['status'],'owners':c['owners'],'source_claim_count':c['source_claim_count'],
        'mapped_claims':len(c['claims']),'new_mappings':sum(x['mapping']['mapping_origin']!='R10_PILOT_EXACT' for x in c['claims'].values()),
        'reused_pilot':sum(x['mapping']['mapping_origin']=='R10_PILOT_EXACT' for x in c['claims'].values()),
        'case_views':sum(len(x['case_view_refs']) for x in c['claims'].values()),
        'case_bindings':sum(len(x['case_binding_ids']) for x in c['claims'].values()),
        'required_edges_selected':sum(len(x['requires']) for x in c['claims'].values()),
        'external_required_mappings':c['external_required_mappings'],'catalog_sha256':digest(c),'acceptedClaims':0}
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=pathlib.Path,default=ROOT);p.add_argument('--wave',choices=['w1','w2','w23','w4','w5','w6','w8','w7','w9','w10'],default='w1');s=p.add_subparsers(dest='command',required=True)
    s.add_parser('summary');s.add_parser('export')
    q=s.add_parser('query');q.add_argument('--language',required=True);q.add_argument('--context',action='append');q.add_argument('--match',default='all');q.add_argument('concepts',nargs='+')
    d=s.add_parser('describe');d.add_argument('claim');d.add_argument('--variant')
    a=p.parse_args();c=build(a.root,additional_owners={'w1':(), 'w2':('K12','K15'), 'w23':('K10','K11','K12','K15'),'w4':('K01','K10','K11','K12','K15'),'w5':('K01','K02','K03','K10','K11','K12','K15'),'w6':('K01','K02','K03','K04','K05','K10','K11','K12','K15'),'w8':('K01','K02','K03','K04','K05','K08','K09','K10','K11','K12','K15'),'w7':('K01','K02','K03','K04','K05','K06','K07','K08','K09','K10','K11','K12','K15'),'w9':('K01','K02','K03','K04','K05','K06','K07','K08','K09','K10','K11','K12','K14','K15','K17'),'w10':('K01','K02','K03','K04','K05','K06','K07','K08','K09','K10','K11','K12','K14','K15','K17','K18','K19')}[a.wave])
    out=summary(c) if a.command=='summary' else c if a.command=='export' else describe(c,a.claim,a.variant) if a.command=='describe' else query(c,a.concepts,a.language,a.context or 'UNSPECIFIED',a.match)
    print(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
if __name__=='__main__':main()
