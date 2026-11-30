"""Frozen source inventory only: never reads unaccepted W4-W6 maps."""
import argparse, collections, hashlib, json, pathlib
ROOT=pathlib.Path(__file__).resolve().parents[5]
WAVES={'W7':('K06','K07'),'W8':('K08','K09'),'W9':('K14','K17'),'W10':('K18','K19')}
PRIOR_OWNERS={'K01','K02','K03','K04','K05','K10','K11','K12','K13','K15','K16'}
EXPECTED_PRIORITY={'K08-CL-DA03@1','K08-CL-DA06@1','K08-CL-DA25@1','K08-CL-DA26@1','K09-CL-MP03@1','K09-CL-MP19@1','K09-CL-MP21@1','K09-CL-MP22@1','K09-CL-MP23@1'}
def need(x,msg):
    if not x:raise ValueError(msg)
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def ref(x):return x['id']+'@'+str(x['revision'])
def load(root):
    idx=json.loads((root/'queries/integration/controller-input.json').read_text())
    pilot=json.loads((root/'pipelines/music-analysis/knowledge-consumption-overlay.json').read_text())['claims']
    records={};edges={};bindings={};pack_files={}
    for e in idx['entries']:
        raw=(root/e['pack']).read_bytes();p=json.loads(raw)
        need(p['owner'] not in pack_files,'duplicate pack owner')
        pack_files[p['owner']]={'path':e['pack'],'sha256':hashlib.sha256(raw).hexdigest(),'manifest':e['manifest'],'manifest_sha256':hashlib.sha256((root/e['manifest']).read_bytes()).hexdigest()}
        for x in p['records']:
            i=ref(x);need(i not in records or records[i]==x,'record identity collision '+i);records[i]=x
        for seq,d in [(p['edges'],edges),(p['bindings'],bindings)]:
            for x in seq:
                i=x['id'];need(i not in d or d[i]==x,'relationship identity collision '+i);d[i]=x
    return records,edges,bindings,pilot,pack_files
def build(root=ROOT):
    r,edges,b,pilot,packs=load(root)
    claims={i:x for i,x in r.items() if x['type']=='Claim'}
    need(len(claims)==1024 and len(pilot)==44 and set(pilot)<=set(claims),'source coverage')
    owner_wave={o:w for w,os in WAVES.items() for o in os}
    remaining={i for i,x in claims.items() if x['owner'] in owner_wave}
    prior={i for i,x in claims.items() if x['owner'] in PRIOR_OWNERS}
    need(len(prior)==652 and len(remaining)==372 and not remaining&prior and prior|remaining==set(claims),'wave partition')
    req=collections.defaultdict(list);sup=collections.defaultdict(list);inbound=collections.defaultdict(list)
    for e in edges.values():
        if e['type']=='requires':
            need(e['from'] in claims and e['to'] in claims,'requires target')
            req[e['from']].append(e);inbound[e['to']].append(e)
        if e['type']=='supported_by':sup[e['from']].append(e)
    def closure(roots):
        seen=set(roots);todo=list(roots)
        while todo:
            for e in req[todo.pop()]:
                i=e['to']
                if i not in seen:seen.add(i);todo.append(i)
        return seen
    priority=closure(prior)&remaining-set(pilot)
    need(priority==EXPECTED_PRIORITY,'priority frozen closure')
    group=collections.defaultdict(list);view=collections.defaultdict(list);byview=collections.defaultdict(list)
    for i,x in r.items():
        if x['type']=='CaseGroup':group[x['claim']].append(i)
        elif x['type']=='CaseView':view[x['group']].append(i)
    for x in b.values():byview[x['view']].append(x)
    rows=[]
    for i in sorted(remaining):
        x=claims[i];gs=sorted(group[i]);vs=sorted(v for g in gs for v in view[g])
        need(len(gs)==1 and len(vs)==4,'case group/view coverage '+i)
        need(all(r[v]['evidenceKind']=='SYNTHETIC_EXPECTED_NOT_OBSERVED' for v in vs),'non-synthetic view')
        ev=sorted({e['to'] for e in sup[i]})
        need(ev and all(r[j]['type']=='Evidence' for j in ev),'evidence locator')
        sources=sorted({s for j in ev for s in r[j]['sources']})
        need(sources and all(r[s]['rights']=='UNKNOWN_NO_IMPORT' for s in sources),'source rights')
        rows.append({'ref':i,'owner':x['owner'],'wave':owner_wave[x['owner']],'d4':x['d4'],'source_kind':x['kind'],'claim_sha256':digest(x),'context_ref':x['context'],'context_sha256':digest(r[x['context']]),'source_refs':sources,'evidence_refs':ev,'evidence_sha256':{j:digest(r[j]) for j in ev},'source_sha256':{j:digest(r[j]) for j in sources},'case_group_refs':gs,'case_view_refs':vs,'case_view_sha256':{v:digest(r[v]) for v in vs},'case_binding_ids':sorted({y['id'] for v in vs for y in byview[v]}),'direct_requires':sorted({e['to'] for e in req[i]}),'direct_requires_edge_ids':sorted(e['id'] for e in req[i]),'inbound_requires_from':sorted({e['from'] for e in inbound[i]}),'transitive_requires':sorted(closure({i})-{i}),'exact_pilot_reuse_candidate':i in pilot,'pilot_sha256':digest(pilot[i]) if i in pilot else None,'priority_external_required':i in priority})
    summary={}
    for w,owners in WAVES.items():
        items=[x for x in rows if x['wave']==w]
        summary[w]={'source_claims':len(items),'new_mapping_candidates':sum(not x['exact_pilot_reuse_candidate'] for x in items),'exact_pilot_reuse_candidates':sum(x['exact_pilot_reuse_candidate'] for x in items),'case_views':sum(len(x['case_view_refs']) for x in items),'direct_requires_edges':sum(len(x['direct_requires_edge_ids']) for x in items),'owners':{o:sum(x['owner']==o for x in items) for o in owners}}
    need(sum(v['new_mapping_candidates'] for v in summary.values())==362,'remaining new count')
    return {'status':'OFFLINE_SOURCE_PREPARATION_ONLY_NO_MAPPING_ADMISSION','source_baseline':'7d4068980b750af2beaa97665219e2d950b3cc9e','source_tree':'cda3bac9c7b3ee9070dc7cfa610e7ce8f6b58338','accepted_base':'cc0eceba6e17a468e256a1997c7a4949007632ef','pending_review_issue':183,'source_claim_count':1024,'remaining_source_claims':372,'remaining_new_candidates':362,'remaining_pilot_reuses':10,'priority_external_required':sorted(priority),'priority_inbound_prior_edges':sorted(e['id'] for e in edges.values() if e['type']=='requires' and e['from'] in prior and e['to'] in priority),'pack_files':packs,'waves':summary,'claims':rows,'acceptedClaims':0,'dispatch_authorized':False,'rights_authorized':False}
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=pathlib.Path,default=ROOT);a=p.parse_args();print(json.dumps(build(a.root),ensure_ascii=False,indent=2,sort_keys=True))
if __name__=='__main__':main()
