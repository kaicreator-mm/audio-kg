"""Read-only current-grant verifier for the selected R4.6 private experiment.

The live controller snapshot is fetched via authenticated gh, never taken from
a recipe or a generated fixture. This verifier does not issue grants or modify
the graph. Under the frozen contract OPEN native predecessors deny dispatch.
"""
import hashlib,json,subprocess,time

REPO='kaicreator-mm/audio-kg'
CONTROL='control/audio-kg-admission'
VERSION='version/v0.2.0-r4.6'
LEDGER='docs/architecture/v020/v02/r4.6/implementation/CONTROLLER-AUTHORITY.json'
CALLER='89a19ee9114b3b551440b313fb95c803e94b31c9'
ROUTE='15b59d8b8a3b3216421549275207d18c2fb571a8'
MANIFEST='4b0951ccf74328e01fa25877680eacac762e31f4'
DISPATCH_DELTA='e78742beec256fb3f9ae4787359356ff8969d791'
ROUTE_BLOB='4463d2a50f7324e18a39e0b4df138a3b17f58a51'
E08_INTEGRATED='bf9be7724b3cb3bc18c4f0a11887b543042eabbe'
E08_RECEIPT='532/7701371117'
MANIFEST_PATH='docs/architecture/v020/v02/r4.6/implementation/U00-PRIVATE-SOURCE-MANIFEST.json'
ROUTE_PATH='pipelines/music-analysis/music_algorithms/r46_mix_headroom.py'
U00='b9e7de938317a913fdcd771dcb20c0a062d27561'
IDS=tuple(range(524,545))
REVIEWS={'u00':'535/7681304576','route':'532/7681308475','caller':'534/7681492902'}

def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def hold(reason,**kw):return dict(state='HOLD',reason=reason,execution_authority=False,**kw)
def require(ok,reason):
    if not ok:raise ValueError(reason)

def fetch_live(max_seconds=12):
    """One bounded graph snapshot, exact-ref ledger fetch, ref readback."""
    import base64
    start=time.monotonic()
    def run(*args):
        rem=max_seconds-(time.monotonic()-start)
        require(rem>0,'GRANT_QUERY_TIMEOUT')
        return json.loads(subprocess.check_output(['gh','api',*args],timeout=rem))
    fields=' '.join('i%d:issue(number:%d){state blockedBy(first:100){nodes{number} pageInfo{hasNextPage}} blocking(first:100){nodes{number} pageInfo{hasNextPage}}}'%(n,n) for n in IDS)
    q='query {repository(owner:"kaicreator-mm",name:"audio-kg"){control:ref(qualifiedName:"refs/heads/'+CONTROL+'"){target{oid}} version:ref(qualifiedName:"refs/heads/'+VERSION+'"){target{oid}} caller:pullRequest(number:552){headRefOid} route:pullRequest(number:551){headRefOid} '+fields+'}}'
    d=run('graphql','-f','query='+q)['data']['repository']
    control=d['control']['target']['oid'];f=run('repos/'+REPO+'/contents/'+LEDGER+'?ref='+control)
    data=base64.b64decode(f['content']);actual=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    require(actual==f['sha'],'LEDGER_BLOB')
    version=d['version']['target']['oid']
    def blob_at(path):
        obj=run('repos/'+REPO+'/contents/'+path+'?ref='+version)
        raw=base64.b64decode(obj['content'])
        digest=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        require(digest==obj['sha'],'VERSION_BLOB')
        return digest
    pins={'manifest':blob_at(MANIFEST_PATH),'route':blob_at(ROUTE_PATH)}
    if version==E08_INTEGRATED:
        lineage=True
    else:
        compare=run('repos/'+REPO+'/compare/'+E08_INTEGRATED+'...'+version+'?per_page=1')
        lineage=(compare['status']=='ahead' and compare['behind_by']==0 and compare['merge_base_commit']['sha']==E08_INTEGRATED)
    q2='query {repository(owner:"kaicreator-mm",name:"audio-kg"){control:ref(qualifiedName:"refs/heads/'+CONTROL+'"){target{oid}} version:ref(qualifiedName:"refs/heads/'+VERSION+'"){target{oid}} caller:pullRequest(number:552){headRefOid} route:pullRequest(number:551){headRefOid}}}'
    z=run('graphql','-f','query='+q2)['data']['repository']
    require(all(d[k]==z[k] for k in ('control','version','caller','route')),'LIVE_REF_DRIFT')
    graph={}
    for n in IDS:
        v=d['i%d'%n]
        require(not v['blockedBy']['pageInfo']['hasNextPage'] and not v['blocking']['pageInfo']['hasNextPage'],'GRAPH_PAGINATION')
        graph[str(n)]=dict(state=v['state'],blocked_by=[p['number'] for p in v['blockedBy']['nodes']],blocking=[p['number'] for p in v['blocking']['nodes']])
    return dict(control=control,version=version,version_pins=pins,version_lineage=lineage,caller=d['caller']['headRefOid'],route=d['route']['headRefOid'],ledger=json.loads(data),ledger_blob=actual,graph=graph)

def native_check(s):
    """No exception for accepted scope under the unchanged native gate."""
    try:
        g=s['graph'];require(set(g)==set(map(str,IDS)),'GRAPH_NODE_SET')
        edges=set()
        for n in IDS:
            v=g[str(n)]
            require(v['state'] in ('OPEN','CLOSED'),'GRAPH_STATE')
            for p in v['blocked_by']:
                require(p in IDS and n in g[str(p)]['blocking'],'GRAPH_REVERSE')
                edges.add((p,n))
            for p in v['blocking']:
                require(p in IDS and n in g[str(p)]['blocked_by'],'GRAPH_REVERSE')
        left=set(IDS)
        while left:
            ready={n for n in left if not any(p in left and q==n for p,q in edges)}
            require(bool(ready),'GRAPH_CYCLE');left-=ready
        required={525,535,534}
        actual=set(g['537']['blocked_by'])
        require(required<=actual,'NATIVE_BASE_DEPENDENCY_MISSING')
        missing_selected=sorted({532}-actual)
        open_predecessors=sorted(n for n in actual if g[str(n)]['state']!='CLOSED')
        return dict(state='READY_NATIVE' if not open_predecessors and not missing_selected else 'HOLD',reason='NATIVE_DEPENDENCIES' if open_predecessors or missing_selected else 'NATIVE_READY',execution_authority=False,open_predecessors=open_predecessors,missing_selected_edges=missing_selected,edges=len(edges),nodes=len(g))
    except (ValueError,KeyError,TypeError) as exc:return hold(str(exc))

def version_check(s):
    """The integrated route and manifest stay pinned while approved version advances."""
    try:
        a=s['ledger'];p=a['private_derivative_policy'];v=s['version']
        require(s['route']==ROUTE and s.get('version_lineage') is True,'ACCEPTED_REF_DRIFT')
        require(s.get('version_pins')=={'manifest':MANIFEST,'route':ROUTE_BLOB},'VERSION_BLOB_DRIFT')
        integration=p['selected_route']['integration']
        require(integration['state']=='ACCEPT_SCOPED_INTEGRATED' and integration['head']==E08_INTEGRATED and integration['receipt']==E08_RECEIPT and p['selected_route']['head']==ROUTE,'E08_INTEGRATION')
        records=a['integration_receipts']
        require(any(r.get('task')==532 and r.get('pr')==551 and r.get('head')==E08_INTEGRATED and r.get('receipt')==E08_RECEIPT for r in records),'E08_INTEGRATION')
        require(bool(records) and records[-1]['head']==v,'VERSION_NOT_RECORDED')
        require(p['manifest']['head']==U00,'MANIFEST_INTEGRATION')
        return dict(state='VERSION_BOUND',execution_authority=False,version=v)
    except (ValueError,KeyError,TypeError,IndexError) as exc:return hold(str(exc))

def verify(s,recipe,pin,*,phase,destination,now):
    """Pure fail-closed check; production caller must supply fetch_live() freshly
    at each phase. A valid grant must already be reserved by external controller.
    recipe.controller_ref is the pre-reservation authorization base, not the
    new commit containing the recipe hash (which would be circular). A live
    reservation binds both the authorization base and immutable recipe pin.
    Actual loaded caller/runtime and one-shot dispatch remain external duties.
    """
    n=native_check(s)
    if n['state']!='READY_NATIVE':
        # Only after an independently accepted exact scope scheduling delta.
        d=s.get('ledger',{}).get('private_derivative_policy',{}).get('dispatch_delta',{})
        if not (n.get('reason')=='NATIVE_DEPENDENCIES' and n.get('open_predecessors')==[534] and n.get('missing_selected_edges')==[] and d.get('state')=='ACCEPT_SCOPED_ACTIVE' and d.get('blob')==DISPATCH_DELTA and type(d.get('review')) is str and d['review']):return n
        if any(s['graph'][str(i)]['state']!='CLOSED' for i in (525,532,535)):return n
    try:
        require(phase in ('BEFORE_STAGE','BEFORE_COMMIT','PUBLISH_MARKER'),'PHASE')
        require(sha(canon(recipe))==pin,'RECIPE_PIN')
        binding=version_check(s)
        if binding['state']!='VERSION_BOUND':return binding
        a=s['ledger'];p=a['private_derivative_policy']
        require(a['state']=='ACTIVE' and a['generation']==1,'CONTROLLER_INACTIVE')
        require(p['manifest']['state']=='ACCEPT_SCOPED_INTEGRATED' and p['manifest']['review']==REVIEWS['u00'] and p['manifest']['blob']==MANIFEST and p['selected_route']['review']==REVIEWS['route'] and p['selected_route']['state']=='ACCEPT_SCOPED_CANDIDATE' and p['selected_caller']['review']==REVIEWS['caller'] and p['selected_caller']['state']=='ACCEPT_SCOPED_ENGINEERING' and p['selected_caller']['head']==CALLER and p['selected_caller'].get('source_blob')=='145f4958d151af6f7f03e301436e52a77fcc4b92','REVIEW_BINDING')
        source=recipe['source'];auth=recipe['authority'];track=source['id']
        require(recipe['scope']=='PRIVATE_RESEARCH_DERIVATIVE' and recipe['route']=='E08_LINKED_UNIFORM_GAIN' and track in ('MM01','MM02'),'SOURCE_SCOPE')
        require(recipe['budget']['candidates']==1 and auth['caller_review']==REVIEWS['caller'] and auth['e08_review']==REVIEWS['route'] and auth['u00_review']==REVIEWS['u00'] and auth['manifest_blob']==MANIFEST,'RECIPE_AUTHORITY')
        grants=a.get('private_experiment_grants',{})
        v=grants.get(track)
        require(type(v) is dict and v.get('state')=='RESERVED' and v.get('recipe_sha256')==pin and v.get('destination')==destination and v.get('claim')==auth['current_claim'] and v.get('native_dependency_receipt')==auth['native_dependency_receipt'] and v.get('remaining_candidates')==1 and v.get('expires_unix',0)>now and v.get('authorization_base_ref')==auth['controller_ref'] and v.get('accepted_caller_head')==CALLER and v.get('accepted_route_head')==ROUTE and v.get('version_head')==s['version'],'CURRENT_EXTERNAL_GRANT')
        claims=[c for c in a['concurrency']['pending_claims'] if c.get('claim')==auth['current_claim'] and c.get('task')==537 and c.get('state')=='RESERVED']
        require(len(claims)==1 and claims[0].get('recipe_sha256')==pin and claims[0].get('source_id')==track and claims[0].get('authorization_base_ref')==auth['controller_ref'] and claims[0].get('version_head')==s['version'],'CURRENT_CLAIM')
        return dict(state='GRANT_VERIFIED',execution_authority=True,phase=phase,recipe_sha256=pin,claim=v['claim'],control=s['control'])
    except (ValueError,KeyError,TypeError) as exc:return hold(str(exc))

def authorize_current(pin,recipe,phase,*,destination,remaining_seconds,cancel):
    """Live callback only, no grant issuance. Caller owns deadline/one-shot use."""
    start=time.monotonic()
    try:
        if cancel() or remaining_seconds<=0:return False
        s=fetch_live(max_seconds=min(12,remaining_seconds))
        q=verify(s,recipe,pin,phase=phase,destination=destination,now=time.time())
        return q['state']=='GRANT_VERIFIED' and not cancel() and time.monotonic()-start<remaining_seconds
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError):return False

def live_native():
    try:return native_check(fetch_live())
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as exc:return hold(str(exc))

if __name__=='__main__':
    print(canon(live_native()).decode())
