"""Read-only preflight, not independent professional acceptance or runtime execution."""
import argparse,collections,hashlib,json,pathlib,subprocess,sys
p=argparse.ArgumentParser()
p.add_argument('--repo',type=pathlib.Path,required=True)
p.add_argument('--head',required=True)
a=p.parse_args()
root=a.repo.resolve()
def git(*args):return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()
def need(v,msg):
    if not v:raise RuntimeError(msg)
need(git('rev-parse','HEAD')==a.head and not git('status','--porcelain'),'exact clean checkout required')
sys.path.insert(0,str(root/'pipelines/knowledge-migration'))
import catalog as c
owners=tuple('K%02d'%n for n in range(1,20) if n not in (13,16))
d=c.build(root,additional_owners=owners)
idx=json.loads((root/'queries/integration/controller-input.json').read_text())
packs=[json.loads((root/e['pack']).read_text()) for e in idx['entries']]
records={};edges=[];bindings=[]
for pack in packs:
    for row in pack['records']:
        ref=c.ref(row);need(ref not in records,'duplicate raw record '+ref);records[ref]=row
    edges.extend(pack['edges']);bindings.extend(pack['bindings'])
claims={i for i,r in records.items() if r['type']=='Claim'}
need(len(claims)==1024 and set(d['claims'])==claims,'source claim coverage')
need(d['records']==records and d['edges']==edges and d['bindings']==bindings,'source graph equality')
req=collections.defaultdict(list)
for e in edges:
    if e['type']=='requires':req[e['from']].append(e['to'])
need(set(d['required_closure'])==claims and not d['external_required_mappings'],'closure coverage')
for i in claims:need(d['required_closure'][i]['requires']==sorted(req[i]),'requires drift '+i)
pilot=json.loads((root/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
need(len(pilot)==44,'pilot inventory')
for i,row in d['claims'].items():
    m=row['mapping']
    if i in pilot:
        need(m['mapping_origin']=='R10_PILOT_EXACT' and all(m[k]==pilot[i][k] for k in ('semantic','scope','annotation')),'pilot drift '+i)
    else:
        need(m['mapping_origin']!='R10_PILOT_EXACT' and not m['candidate_proxies'] and m['symbolic_operation'] is None,'new mapping executable '+i)
        for n,v in m['target_variants'].items():
            r=c.describe(d,i,n)['selected_target']
            need(r['acceptedClaims']==0 and not r['rights_authorized'] and not r['dispatch_authorized'],'target authorization')
            need(all(x['state']=='UNKNOWN' and x['selected_state']==('REQUIRED_UNKNOWN' if x['required'] else 'NOT_REQUIRED_FOR_SELECTED_TARGET') for x in r['conditions']),'condition drift')
# Mechanical expected roots from explicit mapping tags; this is not a relevance oracle.
tags=collections.defaultdict(set)
for i,row in d['claims'].items():
    m=row['mapping']
    for t in (m['semantic']['concepts'] if i in pilot else m['concepts']):tags[t].add(i)
def closure(roots):
    seen=set();todo=list(roots)
    while todo:
        i=todo.pop()
        if i not in seen:
            seen.add(i);todo.extend(req[i])
    return seen
counts=collections.Counter();digest=hashlib.sha256();n=0
def check(terms,lang,ctx,match='all'):
    global n
    q=c.query(d,terms,lang,ctx,match)
    sets=[tags[t] for t in terms]
    expected=set.intersection(*sets) if match=='all' else set.union(*sets)
    need(set(q['matched_roots'])==expected,'root membership')
    need(set(q['dependency_states'])==closure(expected),'closure membership')
    need(set(q['review_roots'])=={i for i in expected if q['root_states'][i]=='INSUFFICIENT_EVIDENCE'},'review roots')
    need(q['acceptedClaims']==0 and not q['dispatch_authorized'] and not q['rights_authorized'] and not q['context_verified'],'query authority')
    need(set(q['dependency_states'].values())<={'NOT_APPLICABLE','SCOPE_CONTEXT_REQUIRED','INSUFFICIENT_EVIDENCE'},'invalid full closure state')
    counts.update(q['root_states'].values());digest.update(c.canonical(q).encode()+b'\n');n+=1
    return q
for lang in c.LANGS:
    for ctx in sorted(c.CONTEXTS):
        for t in sorted(d['concept_registry']):check([t],lang,ctx)
singleton=n
for lang in c.LANGS:
    for match in ('all','any'):
        for terms in (['music_education','learning_retention'],['synthesis','sampling'],['live_audio','performance_safety'],['lexical_tone','history']):
            check(terms,lang,['MYANMAR_HISTORICAL','MYANMAR_SPEECH'],match)
q=check(['lexical_tone'],'zh','MYANMAR_SPEECH');need(q['root_states']['K13-CL-LA02@1']=='NOT_APPLICABLE','LA02 foreign scope')
q=check(['lexical_tone'],'my','UNSPECIFIED');need(q['root_states']['K13-CL-LA03@1']=='SCOPE_CONTEXT_REQUIRED','LA03 missing context')
q=check(['lexical_tone'],'my',['MYANMAR_HISTORICAL','MYANMAR_SPEECH']);need(q['root_states']['K13-CL-LA03@1']=='INSUFFICIENT_EVIDENCE','context not evidence')
# Independent expectations inherited from frozen claim scope and #210 review.
# A corrupt closure is injected only in memory and restored; no source mutation.
for bad in ('K13-CL-LA02@1','not-a-real-claim'):
    node=d['required_closure']['K13-CL-LA02@1']
    saved=node['requires']
    try:
        node['requires']=[bad]
        try:c.query(d,['lexical_tone'],'my','MYANMAR_SPEECH')
        except ValueError as e:need(('cycle' if bad== 'K13-CL-LA02@1' else 'unresolved') in str(e),'wrong graph rejection')
        else:raise RuntimeError('bad dependency accepted')
    finally:node['requires']=saved
neg=2
for args in ((['unknown_concept'],'my'),([], 'my'),(['lyrics'],'xx'),(['lyrics'],'my',['UNSPECIFIED','MYANMAR_SPEECH']),(['lyrics'],'my',['MYANMAR_SPEECH','MYANMAR_SPEECH'])):
    try:c.query(d,*args)
    except ValueError:neg+=1
    else:raise RuntimeError('invalid query accepted')
print(json.dumps({'status':'G06_EXECUTED_CANDIDATE_CATALOG_AUTHOR_EVIDENCE','head':a.head,'tree':git('rev-parse','HEAD^{tree}'),'catalog':c.summary(d),'singleton_requests':singleton,'additional_requests':n-singleton,'negative_requests':neg,'root_state_counts':dict(counts),'query_digest':digest.hexdigest(),'runtime_executed':False,'independent_review':False},sort_keys=True,indent=2))
