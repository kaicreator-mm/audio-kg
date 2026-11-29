"""Read-only re-evaluation contract; no audio, no completion/cache rewrite, no approval.
R3 creates a separately identifiable review candidate from a stored exact context.
A future admission authority can pin independent receipts. Production registry empty.
"""
import json,sqlite3,pathlib
from . import runtime as kr
from .conditions import available,for_rule
from .targets import present,evaluate
APPROVED_REPLAY_RECEIPTS=frozenset()
def digest(obj):return kr.sha(kr.canonical(obj).encode())
def snapshot(db,bundle,profile,content_sha,context_identity,expected_mode=None,expected_backends=None,expected_config=None):
    from unified import identity
    from . import integrity
    import language_profile as lp
    if not all(isinstance(x,str) and kr.HEX.fullmatch(x) for x in (content_sha,context_identity)):raise ValueError("invalid identity")
    lp.validate(profile)
    old,inputs=integrity.read(db,content_sha,'knowledge_context',context_identity,identity)
    fields={'format','bundle','profile','duration_s','source_meta','mode','backends','config','measurements','measurement_order','plans','reference_receipts'}
    if set(inputs)!=fields or inputs['format']!='knowledge-context-binding/4' or inputs['bundle']!=bundle['sha256'] or inputs['profile']!=profile or inputs['reference_receipts']!= {}:raise ValueError("context/profile binding drift")
    mode,backends,duration,cfg=inputs['mode'],inputs['backends'],inputs['duration_s'],inputs['config']
    if mode not in ('cpu','gpu') or not isinstance(backends,list) or len(backends)!=len(set(backends)) or not set(backends)<=set(profile['asr_backends']) or (mode=='cpu' and backends):raise ValueError("context plan drift")
    if expected_mode is not None and mode!=expected_mode or expected_backends is not None and backends!=expected_backends:raise ValueError("completion plan drift")
    if expected_config is not None and cfg!=expected_config:raise ValueError("completion config drift")
    if not isinstance(cfg,dict) or not isinstance(cfg.get('cpu_packages'),dict) or not isinstance(cfg.get('ffmpeg'),str) or not kr.finite(duration) or not .5<=duration<=600:raise ValueError("historical config/duration drift")
    if 'profile' in cfg and cfg['profile']!=profile or 'mode' in cfg and cfg['mode']!=mode or 'asr' in cfg and cfg['asr']!=backends or 'knowledge_bundle_sha256' in cfg and cfg['knowledge_bundle_sha256']!=bundle['sha256']:raise ValueError("historical config binding drift")
    source_meta=kr.observation.validate_source_meta(inputs['source_meta'],duration)
    cpu=cfg['cpu_packages']|{'ffmpeg':cfg['ffmpeg']}
    order=['acoustic','harmony_structure','production']
    if mode=='gpu':
        order+=['separation','arrangement','vocal_pitch']
        for backend in backends:order+=['asr_'+backend,'association_'+backend]
    if inputs['measurement_order']!=order or set(inputs['measurements'])!=set(order) or set(inputs['plans'])!=set(order):raise ValueError("context stage set drift")
    obs={};plans={}
    for n in order:
        entry=inputs['measurements'][n]
        if set(entry)!={'identity','payload_sha256'} or not kr.HEX.fullmatch(entry['identity']):raise ValueError("measurement identity drift")
        p,stage_inputs=integrity.read(db,content_sha,n,entry['identity'],identity)
        plan=kr.method_plan(bundle,profile,n,mode,backends,obs)
        if plan!=inputs['plans'][n] or stage_inputs.get('knowledge_method')!=plan or stage_inputs.get('knowledge_profile')!=profile or stage_inputs.get('duration_s')!=duration or digest(p)!=entry['payload_sha256']:raise ValueError("historical measurement/plan drift")
        if plan['route'] not in ('RUN_BOUNDED_CANDIDATE','DEFERRED_MISSING_CANDIDATE_INPUT','SKIP_KNOWN_SILENCE'):raise ValueError("historical method prohibited")
        if n in ('acoustic','harmony_structure','production'):expected_inputs=cpu
        elif n=='separation':expected_inputs={'model':cfg['models']['demucs_whisper_receipt'],'stems':p['stems']}
        else:
            sep=obs['separation']['payload']
            si={'model':cfg['models']['demucs_whisper_receipt'],'stems':sep['stems']}
            if n in ('arrangement','vocal_pitch'):expected_inputs=cpu|si
            elif n.startswith('asr_'):
                backend=n.split('_',1)[1]
                expected_inputs=si|{'language':lp.language(profile),'asr_model':cfg['models']['demucs_whisper_receipt' if backend=='whisper' else 'omni_receipt']}
            else:
                backend=n.split('_',1)[1]
                expected_inputs={'pitch':obs['vocal_pitch']['identity'],'asr':obs['asr_'+backend]['identity'],'language':lp.language(profile)}
        expected_inputs=expected_inputs|{'knowledge_method':plan,'knowledge_profile':profile,'duration_s':duration,'source_meta':source_meta,'plan_config_sha256':digest(cfg),'ordinal':len(obs),'prior_measurements':{m:{'identity':r['identity'],'payload_sha256':digest(r['payload'])} for m,r in obs.items()}}
        if stage_inputs!=expected_inputs:raise ValueError("historical stage inputs/config drift")
        kr.validate_observation(n,p,profile,duration,plan,source_meta)
        kr.observation.validate_cross(n,p,obs)
        if n.startswith('association_'):
            backend=n.split('_',1)[1]
            if stage_inputs.get('pitch')!=obs['vocal_pitch']['identity'] or stage_inputs.get('asr')!=obs['asr_'+backend]['identity']:raise ValueError("association source binding drift")
        if n=='separation' and stage_inputs.get('stems')!=p.get('stems'):raise ValueError("separation source binding drift")
        if n in ('arrangement','vocal_pitch') or n.startswith('asr_'):
            sep=obs['separation']['payload']
            if stage_inputs.get('stems')!=sep['stems']:raise ValueError("stem source binding drift")
        obs[n]={'identity':entry['identity'],'payload':p};plans[n]=plan
    expected=kr.review(bundle,profile,obs,plans,content_sha,mode=mode,backends=backends)
    kr.request_plan.require_complete(expected["requested_targets"])
    if kr.canonical(old)!=kr.canonical(expected):raise ValueError("historical context semantic drift")
    binding={"content_sha":content_sha,"context_identity":context_identity,"context_payload_sha256":digest(old),
             "original_inputs_sha256":digest(inputs),"overlay_sha256":bundle["sha256"],"profile_sha256":digest(profile),
             "measurements":inputs['measurements']}
    return binding,old,obs
def qualified(receipt,reference,binding,stage,claim,required):
    """Pinned independent v3 receipt, exact payload/snapshot and per-claim conditions.
    An approval registry entry is a separate authority decision, not a local assertion.
    """
    if not isinstance(receipt,bytes) or len(receipt)>1024*1024 or kr.sha(receipt) not in APPROVED_REPLAY_RECEIPTS:return False
    if not isinstance(reference,bytes) or len(reference)>8*1024**2:return False
    try:
        r=json.loads(receipt)
        expected={"format":"audio-kg-independent-reference/3","status":"INDEPENDENT_VERIFIED",
          "snapshot_sha256":digest(binding),"stage":stage,"claim_ref":claim,
          "reference_sha256":kr.sha(reference),"reference_conditions":sorted([{"kind":d["kind"],"category":d["category"],"status":"INDEPENDENTLY_CONFIRMED"} for d in required],key=lambda d:d["kind"])}
        return set(r)==set(expected)|{"review_receipt"} and all(r[k]==v for k,v in expected.items()) and isinstance(r["review_receipt"],str) and bool(r["review_receipt"].strip())
    except (ValueError,TypeError,KeyError):return False

def assess(db,bundle,profile,content_sha,context_identity,expected_snapshot_sha256,receipts=()):
    binding,old,obs=snapshot(db,bundle,profile,content_sha,context_identity)
    if digest(binding)!=expected_snapshot_sha256:raise ValueError("snapshot drift")
    if not isinstance(receipts,(tuple,list)) or len(receipts)>44:raise ValueError("receipt bounds")
    if kr.APPROVED_REFERENCE_DIGESTS:raise RuntimeError("LEGACY_REFERENCE_ADMISSION_DISABLED")
    found=available(obs,content_sha,profile)
    from . import integrity
    from unified import identity
    _,original=integrity.read(db,content_sha,'knowledge_context',context_identity,identity)
    result=kr.review(bundle,profile,obs,old["method_plans"],content_sha,{},original['mode'],original['backends'])
    used=set()
    for rule in result["review_rules"]:
        stage=rule["observation_stage"]
        if stage is None:continue
        scoped=for_rule(obs,stage,content_sha,profile);allowed=set(rule["review_refs"]);states={}
        def walk(i):
            if i in states:return states[i]
            c=bundle["claims"][i];scope=c["scope"];spec=c["semantic"]
            deps=[walk(j) for j in c["requires"]]
            if rule["claim_states"][i]=="NOT_APPLICABLE" or "NOT_APPLICABLE" in deps:status="NOT_APPLICABLE"
            elif i not in allowed or scope["usage"]!="REVIEW_GUIDANCE_ONLY" or scope["tradition"] is not None or scope["vocal_mode"] is not None or not all(present(scoped,k,original["mode"],original["backends"],profile["language"]) for k in spec["candidate_inputs"]) or any(x!="APPLICABLE" for x in deps):status="INSUFFICIENT_EVIDENCE"
            else:
                matches=[j for j,v in enumerate(receipts) if isinstance(v,(tuple,list)) and len(v)==2 and qualified(v[0],v[1],binding,stage,i,spec["typed_contract"]["reference_dimensions"])]
                used.update(matches);status="APPLICABLE" if matches else "INSUFFICIENT_EVIDENCE"
            states[i]=status;return status
        for i in rule["claim_states"]:walk(i)
        rule["replay_advisory_states"]=states
        # Proposed goals and edge roles are independently reviewable, but not
        # adopted as an alternative proof path through the original graph.
        rule["proposed_goal_results"]={i:evaluate(bundle["claims"][i],"VERIFY_TARGET",scoped,profile["language"],rule["claim_states"][i],original['mode'],original['backends']) for i in allowed}
        rule["proposed_dependency_conditions"]={i:[{"to":e["to"],"role":e["role"],
            "proposed_condition":"TARGET_METRIC_REQUIRED" if e["role"]=="NECESSARY_METRIC_PREMISE" else "CONDITIONAL_ON_TARGET_OR_REPRESENTATION" if e["role"].startswith(("CONDITIONAL","REPRESENTATION")) else "BACKGROUND_OR_DEFINITION_NOT_SAME_STAGE_OBSERVATION",
            "effective":"REQUIRED_UNCHANGED_PENDING_INDEPENDENT_ADOPTION"} for e in bundle["claims"][i]["semantic"]["typed_contract"]["proposed_edges"]] for i in allowed}
        rule["replay_dependency_dispositions"]={i:[dict(e,dependency_state=states[e["to"]],
            route=("ORIGINAL_REQUIRED_PENDING_ROLE_REVIEW" if e["role"]!="NECESSARY_METRIC_PREMISE" else "REQUIRED_METRIC_ADVISORY")) for e in bundle["claims"][i]["semantic"]["typed_contract"]["proposed_edges"]] for i in states}
    return {"format":"audio-kg-reference-replay-candidate/3","status":"REVIEW_REQUIRED_PINNED_REFERENCE_PRESENT" if used else "REVIEW_REQUIRED_NO_APPROVED_REFERENCE",
            "snapshot":binding,"snapshot_sha256":digest(binding),"ignored_unapproved_receipt_count":len(receipts)-len(used),
            "qualified_receipt_count":len(used),"prior_context_unchanged":True,"measurement_reexecution":False,"acceptedClaims":0,
            "reference_approval":False,"review":result,
            "candidate_inputs_available":sorted(found)}
