"""Consume an already independently reserved private experiment exactly once.
No grant issuer, generated callback, or direct worker entry point.
"""
import copy,hashlib,json,os,pathlib,re,secrets,stat,subprocess,sys,time
from . import r46_current_grant as grant
from . import r46_stereo_candidate as caller

REVIEW='534/7701644744'
CALLER_BLOB='145f4958d151af6f7f03e301436e52a77fcc4b92'
VERIFIER_BLOB='c21bb50a78c5a5b6d665e61f5df770f7e32ebe93'
def require(ok,reason):
    if not ok:raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def canon(x):return grant.canon(x)
def result(reason,**kw):return dict(state='HOLD',reason=reason,execution_authority=False,**kw)
def _active(s):
    p=s['ledger']['private_derivative_policy']['dispatch_delta']
    require(p['state']=='ACCEPT_SCOPED_ACTIVE' and p['blob']==grant.DISPATCH_DELTA and p['review']==REVIEW,'DISPATCH_REVIEW')
def _records(a,r):
    track=r['source']['id'];claim=r['authority']['current_claim']
    v=a['private_experiment_grants'][track]
    cs=[c for c in a['concurrency']['pending_claims'] if c.get('claim')==claim and c.get('task')==537]
    require(len(cs)==1 and v['claim']==claim,'CLAIM')
    return v,cs[0]
def _bound(s,r,pin,destination,*,now,phase,code,run_id=None):
    _active(s)
    q=grant.verify(s,r,pin,phase=phase,destination=destination,now=now)
    require(q['state']=='GRANT_VERIFIED',q.get('reason','GRANT'))
    v,c=_records(s['ledger'],r)
    require(v.get('code_pins')==code and c.get('code_pins')==code,'LOADED_CODE_BINDING')
    require(code['caller']==CALLER_BLOB and code['verifier']==VERIFIER_BLOB,'ACCEPTED_CODE')
    require(type(v.get('issuer_receipt')) is str and re.fullmatch(r'537/[0-9]+',v['issuer_receipt']) and c.get('issuer_receipt')==v['issuer_receipt'],'INDEPENDENT_ISSUER_RECEIPT')
    require(v.get('runtime_sha256')==sha(canon(r['runtime'])) and c.get('runtime_sha256')==v['runtime_sha256'],'RUNTIME_BINDING')
    d=v.get('dispatch',{})
    require(c.get('dispatch')==d,'DISPATCH_CLAIM_BINDING')
    if run_id is None:
        require(d=={'state':'READY_ONCE'},'ALREADY_DISPATCHED')
    else:
        require(d.get('state')=='IN_FLIGHT' and d.get('run_id')==run_id,'NOT_CURRENT_INVOCATION')
    return v,c
def start_transition(s,r,pin,destination,*,now,code,run_id):
    """Pure proposal; no effect until external ledger CAS succeeds."""
    _bound(s,r,pin,destination,now=now,phase='BEFORE_STAGE',code=code)
    require(type(run_id) is str and re.fullmatch('[0-9a-f]{64}',run_id),'RUN_ID')
    a=copy.deepcopy(s['ledger']);v,c=_records(a,r)
    d=dict(state='IN_FLIGHT',run_id=run_id,started_unix=now)
    v['dispatch']=d;c['dispatch']=copy.deepcopy(d)
    return a
def terminal_transition(s,r,pin,destination,*,run_id,outcome,now):
    """Consume even refusal; never reset to READY or automatically retry.
    Terminal recording is allowed after expiry, but only for same invocation.
    """
    a=copy.deepcopy(s['ledger']);v,c=_records(a,r)
    require(v['state']=='RESERVED' and v['recipe_sha256']==pin and v['destination']==destination and c['state']=='RESERVED' and c['recipe_sha256']==pin,'TERMINAL_BINDING')
    d=v['dispatch'];require(d==c.get('dispatch') and d.get('state')=='IN_FLIGHT' and d.get('run_id')==run_id,'TERMINAL_INVOCATION')
    require(outcome.get('state') in ('COMMITTED_PRIVATE_CANDIDATE','HOLD','EXECUTION_EXCEPTION'),'TERMINAL_OUTCOME')
    d=dict(state='CONSUMED',run_id=run_id,terminal_unix=now,outcome=outcome)
    v.update(state='CONSUMED',remaining_candidates=0,dispatch=d);c.update(state='CONSUMED',dispatch=copy.deepcopy(d))
    # Leave claim visible until independent actual output/terminal disposition.
    return a
def _api(*args,payload=None,timeout=12):
    command=['gh','api',*args]
    if payload is not None:command+=['--input','-']
    raw=subprocess.check_output(command,input=None if payload is None else canon(payload),timeout=timeout)
    return json.loads(raw)
def cas(expected,ledger,*,message):
    """Authenticated non-force ref update of a single-parent commit.
    A competing update cannot fast-forward to this sibling commit.
    No retries; ambiguous transport outcome requires readback/reconciliation.
    """
    prefix='repos/'+grant.REPO+'/';ref='git/ref/heads/'+grant.CONTROL
    require(_api(prefix+ref)['object']['sha']==expected,'CAS_STALE')
    parent=_api(prefix+'git/commits/'+expected)
    import base64
    data=json.dumps(ledger,indent=2,ensure_ascii=True).encode()+b'\n'
    b=_api('--method','POST',prefix+'git/blobs',payload=dict(content=base64.b64encode(data).decode(),encoding='base64'))
    require(b['sha']==blob(data),'CAS_BLOB')
    t=_api('--method','POST',prefix+'git/trees',payload=dict(base_tree=parent['tree']['sha'],tree=[dict(path=grant.LEDGER,mode='100644',type='blob',sha=b['sha'])]))
    c=_api('--method','POST',prefix+'git/commits',payload=dict(message=message,tree=t['sha'],parents=[expected]))
    require(_api(prefix+ref)['object']['sha']==expected,'CAS_STALE')
    _api('--method','PATCH',prefix+'git/refs/heads/'+grant.CONTROL,payload=dict(sha=c['sha'],force=False))
    require(_api(prefix+ref)['object']['sha']==c['sha'],'CAS_READBACK')
    return c['sha']
def _code_pins():
    files={'runner':pathlib.Path(__file__),'caller':pathlib.Path(caller.__file__),'verifier':pathlib.Path(grant.__file__)}
    pins={k:blob(v.read_bytes()) for k,v in files.items()}
    require(pins['caller']==CALLER_BLOB and pins['verifier']==VERIFIER_BLOB,'ACCEPTED_CODE')
    # Caller independently checks algorithm source files inside worker.
    import importlib.util
    root=pathlib.Path(importlib.util.find_spec('music_algorithms').origin).parent
    require(all(blob((root/n).read_bytes())==h for n,h in caller.PINS.items()),'IMPLEMENTATION_PIN')
    return pins
def _private_destination(path):
    dest=pathlib.Path(path)
    require(dest.is_absolute() and dest.parent.resolve()==dest.parent and dest.parent.is_dir() and not dest.exists() and not dest.is_symlink(),'DESTINATION')
    st=dest.parent.stat()
    require(st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700,'PRIVATE_PARENT')
    return dest
def execute_once(source,recipe,pin,destination,*,manifest,cancel=lambda:False):
    """Trusted execution host only. Requires authenticated gh and existing grant.
    No credential acquisition, no self-issuance. Uncertain CAS or terminal
    write leaves IN_FLIGHT (or CONSUMED), never authorizes a retry.
    """
    run_id=secrets.token_hex(32);started=False
    try:
        require(recipe['scope']=='PRIVATE_RESEARCH_DERIVATIVE' and sha(canon(recipe))==pin,'RECIPE')
        dest=_private_destination(destination);source=pathlib.Path(source)
        require(source.is_file() and not source.is_symlink() and 0<source.stat().st_size<=64*1024**2,'SOURCE')
        caller.validate(recipe,source.read_bytes(),manifest)
        require(caller.runtime()==recipe['runtime'],'RUNTIME_PIN')
        code=_code_pins()
        require(not cancel(),'CANCELLED')
        s=grant.fetch_live(max_seconds=25)
        a=start_transition(s,recipe,pin,str(dest),now=time.time(),code=code,run_id=run_id)
        # Require successful CAS readback before invoking caller even once.
        cas(s['control'],a,message='Consume one-shot private dispatch slot '+run_id)
        started=True
        deadline=time.monotonic()+recipe['budget']['max_seconds']
        def authorize(p,r,phase):
            try:
                if cancel() or time.monotonic()>=deadline:return False
                require(p==pin and sha(canon(r))==pin and _code_pins()==code,'RECIPE_OR_CODE_DRIFT')
                s=grant.fetch_live(max_seconds=min(12,deadline-time.monotonic()))
                _bound(s,r,p,str(dest),now=time.time(),phase=phase,code=code,run_id=run_id)
                return not cancel() and time.monotonic()<deadline
            except Exception:return False
        try:
            q=caller.execute_candidate(source,recipe,pin,dest,manifest=manifest,authorize=authorize,cancel=cancel)
        except Exception as exc:
            q=result('CALLER_EXCEPTION',exception_type=type(exc).__name__)
            q['state']='EXECUTION_EXCEPTION'
        # Only record non-media receipt data. No source/audio transfer to GitHub.
        outcome={k:q[k] for k in ('state','reason','recipe_sha256','source_sha256','wav_sha256','output_pcm_sha256','clock_id','rate','frames','channels','gain_db','input_peak','output_peak','input_lufs','output_lufs','matched_control_max_residual','stereo_correlation_delta','exception_type') if k in q}
        try:
            s=grant.fetch_live(max_seconds=25)
            a=terminal_transition(s,recipe,pin,str(dest),run_id=run_id,outcome=outcome,now=time.time())
            control=cas(s['control'],a,message='Record terminal private dispatch '+run_id)
        except Exception as exc:
            return result('TERMINAL_RECONCILIATION_REQUIRED',run_id=run_id,caller_outcome=outcome,exception_type=type(exc).__name__,retry_allowed=False)
        return dict(q,terminal_control=control,run_id=run_id,retry_allowed=False)
    except Exception as exc:
        return result('DISPATCH_REFUSED',detail=str(exc),run_id=run_id,start_confirmed=started,retry_allowed=False)
if __name__=='__main__':
    # CLI consumes only sealed local files and externally reserved authority.
    if len(sys.argv)!=5:sys.exit(2)
    source,recipe_file,manifest_file,dest=sys.argv[1:]
    r=json.loads(pathlib.Path(recipe_file).read_bytes());pin=sha(canon(r))
    print(canon(execute_once(source,r,pin,dest,manifest=pathlib.Path(manifest_file).read_bytes())).decode())
