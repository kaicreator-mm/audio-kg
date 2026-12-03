"""B exact runtime advisory re-evaluation of original A-verified packets.
Must run only with separate #213 scoped admission. Never rebind A identities as B.
"""
import argparse,os,pathlib,json,sys,collections
from prepare_ab_replay import canonical,write,runtime_pin,B_HEAD,B_TREE,B_MANIFEST,A_MANIFEST,A_DB,CANDIDATE_DB
from resolve_scope import read_pinned,require
from build_human_package import sha
P=pathlib.Path
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for n in ('contract','packet','admission','b-runtime','out'):p.add_argument('--'+n,type=P,required=True)
    for n in ('contract-pin','admission-pin'):p.add_argument('--'+n,required=True)
    a=p.parse_args();c=read_pinned(a.contract,a.contract_pin);adm=read_pinned(a.admission,a.admission_pin)
    require(c['format']=='ab-readonly-replay-contract/1' and c['b_head']==B_HEAD and c['b_tree']==B_TREE and c['b_runtime_manifest']==B_MANIFEST and c['a_runtime_manifest']==A_MANIFEST and c['a_db_sha256']==A_DB and c['candidate_db_sha256']==CANDIDATE_DB and c['mode']=='CPU_READ_ONLY_HISTORICAL_REVIEW' and c['gpu'] is False and c['model_execution'] is False and c['source_acquisition'] is False and c['reference_admission'] is False and c['acceptedClaims']==0,'contract identity')
    require(adm.get('decision')=='ADMIT_ONE_BOUNDED_AB_READONLY_REPLAY' and adm.get('independent') is True and adm.get('contract_sha256')==a.contract_pin and adm.get('b_head')==B_HEAD and type(adm.get('review_comment_id')) is int,'separate #213 admission required')
    packet=read_pinned(a.packet,c['packet_sha256']);require(packet['format']=='historical-a-replay-packet/1' and packet['a_runtime_manifest']==A_MANIFEST and packet['a_db_sha256']==A_DB and packet['candidate_db_sha256']==CANDIDATE_DB and packet['scope_sha256']==c['scope_sha256'] and packet['acceptedClaims']==0,'packet binding')
    require(len(packet['contexts'])==c['songs']==6 and len(packet['clip_links'])==c['candidate_rows']==168,'cohort bounds')
    require(runtime_pin(a.b_runtime,B_MANIFEST)==45,'B runtime files')
    require(a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'fresh private output')
    sys.path.insert(0,str(a.b_runtime))
    from knowledge_consumption import runtime
    bundle=runtime.load();out=[];errors=collections.Counter()
    for h,r in sorted(packet['contexts'].items()):
        try:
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
            require(review['acceptedClaims']==0,'candidate only');runtime.request_plan.require_complete(review['requested_targets'])
            out.append(dict(content_sha=h,original_context_identity=r['binding']['context_identity'],status='B_ADVISORY_REVIEW_COMPLETED',semantic_equal=runtime.canonical(review)==runtime.canonical(r['original_review']),review=review,acceptedClaims=0))
        except (ValueError,KeyError,TypeError) as e:
            # No private payloads or exception messages in public aggregate.
            errors[type(e).__name__]+=1
            out.append(dict(content_sha=h,status='B_ADVISORY_INCOMPATIBLE',error_type=type(e).__name__,acceptedClaims=0))
    result=dict(format='ab-readonly-replay-result/1',contract_sha256=a.contract_pin,packet_sha256=c['packet_sha256'],b_head=B_HEAD,rows=out,acceptedClaims=0,producer_reexecution=False,original_stage_identity_preserved=True)
    write(a.out,result)
    passed=sum(r['status']=='B_ADVISORY_REVIEW_COMPLETED' for r in out)
    print(canonical(dict(status='B_ADVISORY_REPLAY_COMPLETE' if passed==6 else 'B_ADVISORY_REPLAY_INCOMPATIBLE',completed=passed,incompatible=6-passed,semantic_equal=sum(r.get('semantic_equal',False) for r in out),error_types=dict(errors),result_sha256=sha(a.out),acceptedClaims=0)))
    if passed!=6:raise SystemExit(1)
if __name__=='__main__':main()
