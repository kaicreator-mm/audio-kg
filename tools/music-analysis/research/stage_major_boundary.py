"""Bind phase child outputs to external foreground supervision evidence.

No dispatch code. The supervisor/observer must be trusted by the operator,
not supplied by the child. This validates a received evidence contract,
not the truth of arbitrary caller-provided observations.
"""
from stage_major import require,sha,digest,read_json,artifact,PHASES,ishash,track_ids_ok
from stage_major_cpu import write
import pathlib
P=pathlib.Path
def request(root,work,name,inputs,plan_sha,runtime,limits,code_sha,arm,config_sha,duration=None,source_pcm=True):
    """source_pcm=False: an admitted plan, whose source role is original
    bytes. Recorded in the request only then, so a synthetic request keeps
    its reviewed shape."""
    require(ishash(plan_sha) and ishash(runtime) and ishash(code_sha) and ishash(config_sha),'pins')
    require(arm in ('stage-major','original-isolated'),'arm binding')
    needs=next(n for p,n,o in PHASES if p==name)
    require(track_ids_ok(list(inputs)) and all(set(x)==set(needs) for x in inputs.values()),'request inputs')
    d={'profile':'standard-120','max_seconds':120,'max_bytes':64*1024**2}|(duration or {})
    require(set(d)=={'profile','max_seconds','max_bytes'} and type(d['max_seconds']) is int and 120<=d['max_seconds']<=600 and d['max_bytes']>=64*1024**2,'duration profile')
    for x in inputs.values():
        for k,a in x.items():require(artifact(root/a['path'],k,root,d['max_seconds'],d['max_bytes'],source_pcm)==a,'request artifact drift')
    require(set(limits)=={'memory_max','memory_swap_max','tasks_max','runtime_max_us'} and all(type(v) is int for v in limits.values()) and limits['memory_swap_max']==0 and all(limits[k]>0 for k in ('memory_max','tasks_max','runtime_max_us')),'bounded limits')
    p=work/'request.json'
    write(p,{'phase':name,'plan':plan_sha,'runtime':runtime,'code_sha256':code_sha,'arm':arm,'config_sha256':config_sha,'inputs':inputs,'limits':limits,'duration':d}|({} if source_pcm else {'source_pcm':False}))
    p.chmod(0o400)
    return p
def accept(root,work,req,observed):
    """External observer binds actual foreground unit start and terminal,
    effective cgroup limits and child result. Missing observation refuses.
    """
    r=read_json(req);res=work/'child-result.json';d=r.get('duration',{'max_seconds':120,'max_bytes':64*1024**2});ms,mb=d['max_seconds'],d['max_bytes'];sp=r.get('source_pcm',True)
    require(set(observed)=={'request_sha256','result_sha256','invocation_id','exit_code','result','main_pid','control_pid','active_state','effective_limits','memory_peak','swap_peak'},'supervision coverage')
    require(observed['request_sha256']==sha(req) and observed['result_sha256']==sha(res),'supervised request/result binding')
    v=observed['invocation_id']
    require(isinstance(v,str) and len(v)==32 and all(c in '0123456789abcdef' for c in v) and int(v,16)>0,'invocation')
    require(type(observed['exit_code']) is int and observed['exit_code']==0 and observed['result']=='success' and observed['active_state']=='inactive' and all(type(observed[k]) is int and observed[k]==0 for k in ('main_pid','control_pid')),'terminal success')
    require(observed['effective_limits']==r['limits'],'effective limit drift')
    require(type(observed['memory_peak']) is int and 0<observed['memory_peak']<=r['limits']['memory_max'] and type(observed['swap_peak']) is int and observed['swap_peak']==0,'resource observation')
    z=read_json(res)
    require(set(z)=={'request_sha256','runtime','outputs'} and z['request_sha256']==sha(req) and z['runtime']==r['runtime'],'child receipt')
    expected=next(o for p,n,o in PHASES if p==r['phase'])
    require(set(z['outputs'])==set(r['inputs']),'child track coverage')
    outputs={}
    for sid,refs in z['outputs'].items():
        require(set(refs)==set(expected),'child role coverage')
        outputs[sid]={}
        for role,a in refs.items():
            p=root/a['path'];require(p.resolve().is_relative_to(work.resolve()) and artifact(p,role,root,ms,mb)==a,'child output binding')
            outputs[sid][role]=str(p)
    for refs in r['inputs'].values():
        for role,a in refs.items():require(artifact(root/a['path'],role,root,ms,mb,sp)==a,'post-child input drift')
    # Save exact evidence for later independent rehash, never synthesize
    # observed terminal facts from the child's claimed result.
    e=work/'supervision.json';write(e,observed);e.chmod(0o400)
    return {'runtime':r['runtime'],'terminal':sha(e),'outputs':outputs}
