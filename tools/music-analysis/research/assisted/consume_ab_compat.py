"""One successor replay of only the failed historical A contexts.
Original accepted B successful rows are inherited, never rewritten.
The controller must authenticate the new exact independent admission.
"""
import argparse,collections,os,pathlib,sys
from prepare_ab_replay import canonical,write,runtime_pin,A_DB,CANDIDATE_DB
from resolve_scope import read_pinned,require
from build_human_package import sha
P=pathlib.Path
B_HEAD='0cc7c25a07ca589cd1eb3cbf31fb69fcc689ceef'
B_TREE='f33b001eadbb67afb6f5049d2e37589026509c92'
B_MANIFEST='cdad98160523e333566b131d4e4ff15b9da5aebae2e64b1cee9381486ff09312'
ORIGINAL_CONTRACT='19545c24d356fe4da5aa1ebcfff9e865775d11e15f16532ea4437b5b20046841'
PACKET='4b92098b3e193e977ca45c9a8152d82416da4743c633c6d841f336bc6a306f1e'
PREVIOUS='7e93a1af4440ef65dddd4faa903b65c821c7a41049b2d281bb7ef12f92528f13'
DECISION='ADMIT_ONE_BOUNDED_AB_THREE_CONTEXT_COMPAT_REPLAY'
CONTRACT=dict(format='ab-compat-replay-contract/1',original_contract_sha256=ORIGINAL_CONTRACT,packet_sha256=PACKET,previous_result_sha256=PREVIOUS,b_head=B_HEAD,b_tree=B_TREE,b_manifest_sha256=B_MANIFEST,a_db_sha256=A_DB,candidate_db_sha256=CANDIDATE_DB,replay_contexts=3,inherited_contexts=3,gpu=False,model_execution=False,source_acquisition=False,acceptedClaims=0)
def select(packet,previous):
    require(packet['format']=='historical-a-replay-packet/1' and packet['acceptedClaims']==0 and len(packet['contexts'])==6,'packet scope')
    require(previous['format']=='ab-readonly-replay-result/1' and previous['contract_sha256']==ORIGINAL_CONTRACT and previous['packet_sha256']==PACKET and previous['acceptedClaims']==0 and previous['producer_reexecution'] is False and previous['original_stage_identity_preserved'] is True,'previous result identity')
    require(len(previous['rows'])==6 and {r['content_sha'] for r in previous['rows']}==set(packet['contexts']),'exact previous context set')
    passed=[];failed=[]
    for r in previous['rows']:
        h=r['content_sha'];ctx=packet['contexts'][h];p=ctx['observations']['asr_whisper']['payload']
        if r['status']=='B_ADVISORY_REVIEW_COMPLETED':
            require(r['semantic_equal'] is True and r['review']==ctx['original_review'] and 'decoder_abstention' not in p and r['original_context_identity']==ctx['binding']['context_identity'],'inherited accepted value')
            passed.append(r)
        else:
            require(r['status']=='B_ADVISORY_INCOMPATIBLE' and r['error_type']=='ValueError' and 'decoder_abstention' in p,'failed subset')
            failed.append(h)
    require(len(passed)==len(failed)==3,'exact failed subset')
    return passed,sorted(failed)
def review_one(runtime,bundle,h,r):
    obs={};plans={}
    require(r['binding']['content_sha']==h and r['binding']['overlay_sha256']==bundle['sha256'],'historical context binding')
    for stage in ['acoustic','harmony_structure','production','separation','arrangement','vocal_pitch']+[s for b in r['backends'] for s in ('asr_'+b,'association_'+b)]:
        v=r['observations'][stage];old=r['binding']['measurements'][stage]
        require(v['identity']==old['identity'] and runtime.sha(runtime.canonical(v['payload']).encode())==old['payload_sha256'],'original payload binding')
        plan=runtime.method_plan(bundle,r['profile'],stage,r['mode'],r['backends'],obs)
        runtime.validate_observation(stage,v['payload'],r['profile'],r['duration_s'],plan,r['source_meta'])
        runtime.observation.validate_cross(stage,v['payload'],obs)
        obs[stage]=v;plans[stage]=plan
    review=runtime.review(bundle,r['profile'],obs,plans,h,mode=r['mode'],backends=r['backends'])
    require(review['acceptedClaims']==0,'candidate only')
    runtime.request_plan.require_complete(review['requested_targets'])
    return dict(content_sha=h,original_context_identity=r['binding']['context_identity'],status='B_ADVISORY_REVIEW_COMPLETED',semantic_equal=runtime.canonical(review)==runtime.canonical(r['original_review']),review=review,acceptedClaims=0)
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for n in ('contract','packet','previous','admission','b-runtime','out'):p.add_argument('--'+n,type=P,required=True)
    for n in ('contract-pin','admission-pin'):p.add_argument('--'+n,required=True)
    a=p.parse_args();c=read_pinned(a.contract,a.contract_pin);adm=read_pinned(a.admission,a.admission_pin)
    require(c==CONTRACT,'exact successor contract')
    require(adm.get('decision')==DECISION and adm.get('independent') is True and adm.get('contract_sha256')==a.contract_pin and adm.get('b_head')==B_HEAD and type(adm.get('review_comment_id')) is int,'new independent admission')
    packet=read_pinned(a.packet,PACKET);previous=read_pinned(a.previous,PREVIOUS);passed,failed=select(packet,previous)
    require(runtime_pin(a.b_runtime,B_MANIFEST)==45,'successor runtime files')
    require(a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'fresh private result')
    sys.path.insert(0,str(a.b_runtime))
    from knowledge_consumption import runtime
    bundle=runtime.load();out=[];errors=collections.Counter()
    for h in failed:
        try:out.append(review_one(runtime,bundle,h,packet['contexts'][h]))
        except (ValueError,KeyError,TypeError) as e:
            errors[type(e).__name__]+=1;out.append(dict(content_sha=h,status='B_ADVISORY_INCOMPATIBLE',error_type=type(e).__name__,acceptedClaims=0))
    count=sum(x['status']=='B_ADVISORY_REVIEW_COMPLETED' and x['semantic_equal'] is True for x in out)
    result=dict(format='ab-compat-replay-result/1',contract_sha256=a.contract_pin,packet_sha256=PACKET,previous_result_sha256=PREVIOUS,b_head=B_HEAD,inherited_rows=passed,replayed_rows=out,acceptedClaims=0,producer_reexecution=False,original_stage_identity_preserved=True)
    write(a.out,result)
    print(canonical(dict(status='B_COMPAT_REPLAY_COMPLETE' if count==3 else 'B_COMPAT_REPLAY_NOT_EQUIVALENT',replayed=3,replayed_semantically_equal=count,inherited=3,errors=dict(errors),result_sha256=sha(a.out),acceptedClaims=0)))
    if count!=3:raise SystemExit(1)
if __name__=='__main__':main()
