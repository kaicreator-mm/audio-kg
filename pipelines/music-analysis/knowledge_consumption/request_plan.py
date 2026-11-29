"""Bounded execution contract for explicit profile targets.
All explicit targets are required to be reachable before any audio work.
Candidate collection can return an empty result, never silently complete a goal.
No independent evidence or execution authority is granted by knowledge.
"""
from . import targets
from .discovery import discover
from .conditions import for_rule

# Each supported explicit target must have an actual producer and a scoped
# claim/proxy contract. Association additionally requires actual overlapping
# candidate inputs (checked by the real runtime stage).
BASIS={
 'harmony_structure':{'K10-CL-EV07@1':'chord_candidates'},
 'production':{'K09-CL-MP16@1':'level_proxies'},
 'vocal_pitch':{'K05-CL-VS20@1':'pitch_frames'},
 'asr':{'K10-CL-EV12@1':'transcript'},
 'association':{'K05-CL-VS20@1':'pitch_frames','K10-CL-EV12@1':'transcript'}
}
def plan(bundle,profile,mode,backends):
    import language_profile as lp
    lp.validate(profile)
    if mode not in ('cpu','gpu') or not isinstance(backends,(list,tuple)) or any(b not in profile['asr_backends'] for b in backends) or len(set(backends))!=len(backends) or mode=='cpu' and backends:raise ValueError('target plan mode/backend')
    result={}
    for kind,target in sorted(profile.get('analysis_targets',{}).items()):
        stages=[kind] if kind in ('harmony_structure','production') or kind=='vocal_pitch' and mode=='gpu' else [kind+'_'+b for b in backends] if kind in ('asr','association') and mode=='gpu' else []
        supported=target==lp.ANALYSIS_TARGETS[kind][0]
        status='READY' if supported and stages else 'NEED_UNSUPPORTED_TARGET' if not supported else 'TARGET_RESOURCE_UNAVAILABLE'
        # Verify the proposed goal contract AND original closure, not just target strings.
        bases=[]
        for ref,proxy in BASIS[kind].items():
            # Association uses the pitch contract in its own original vocal-pitch scope.
            policy='vocal_pitch' if kind=='association' and proxy=='pitch_frames' else kind
            scope=discover(bundle,policy,profile['language'])
            claim=bundle['claims'][ref]
            decision=targets.evaluate(claim,'COLLECT_CANDIDATE',{},profile['language'],scope['claim_states'].get(ref,'NOT_APPLICABLE'),mode,backends)
            bases.append({'ref':ref,'proxy':proxy,'policy':policy,'route':decision['route']})
            if status=='READY' and (proxy not in claim['semantic']['goal_contract']['candidate_proxies'] or ref not in scope['review_refs'] or decision['route']!='REQUEST_BOUNDED_MEASUREMENT'):
                status='TARGET_KNOWLEDGE_PRECONDITION_FAILED'
        result[kind]={'target':target,'stages':stages,'status':status,'supported':supported,'basis':bases}
    return result
class TargetFailure(ValueError):
    def __init__(self,code,details):
        self.code=code;self.details=details
        import json
        super().__init__(code+': '+json.dumps(details,sort_keys=True))
def require_ready(plan):
    bad={k:v for k,v in plan.items() if v['status']!='READY'}
    if bad:
        raise TargetFailure('EXPLICIT_TARGET_PREFLIGHT',bad)
def results(bundle,profile,mode,backends,observations,plans,content_sha):
    requested=plan(bundle,profile,mode,backends);require_ready(requested)
    for kind,r in requested.items():
        outcomes={}
        for stage in r['stages']:
            if stage not in observations or stage not in plans:raise ValueError('explicit target stage missing')
            p=observations[stage]['payload'];method=plans[stage]
            if method['requested_target']!=r['target']:raise ValueError('explicit target method drift')
            # The goal uses ONLY the actual stage's candidate producer(s).
            names=[stage] if kind!='association' else ['vocal_pitch','asr_'+stage.split('_',1)[1]]
            found=for_rule({n:observations[n] for n in names},stage,content_sha,profile)
            decisions=[]
            for b in r['basis']:
                scope=discover(bundle,b['policy'],profile['language'])
                decision=targets.evaluate(bundle['claims'][b['ref']],'COLLECT_CANDIDATE',found,profile['language'],scope['claim_states'][b['ref']],mode,backends)
                decisions.append({'claim':b['ref'],'route':decision['route']})
            positive=all(d['route']=='CANDIDATE_AVAILABLE_NOT_VERIFIED' for d in decisions)
            if kind=='association':positive=positive and p['status']=='CHUNK_ASSOCIATION_ONLY'
            outcomes[stage]={'status':'CANDIDATE_AVAILABLE_NOT_VERIFIED' if positive else 'TARGET_INCOMPLETE_NO_CANDIDATE','stage_identity':observations[stage]['identity'],'observation_status':p['status'],'method_route':method['route'],'decisions':decisions}
        r['outcomes']=outcomes
        r['status']='CANDIDATE_AVAILABLE_NOT_VERIFIED' if all(o['status']=='CANDIDATE_AVAILABLE_NOT_VERIFIED' for o in outcomes.values()) else 'TARGET_INCOMPLETE_NO_CANDIDATE'
    return requested
def require_complete(results):
    bad={k:r for k,r in results.items() if r['status']!='CANDIDATE_AVAILABLE_NOT_VERIFIED'}
    if bad:raise TargetFailure('EXPLICIT_TARGET_INCOMPLETE',bad)
