"""Compute an exact local execution plan from a frozen selection; no inference."""
import argparse,json,os,pathlib,types
from resume_completed import load_runtime,EXECUTION_MANIFEST,valid_hash,digest
from local_prepare import pinned,private_root,fresh_output,publish
P=pathlib.Path

def plan(u,profile,manifest,expected,mode,backends,gpu_root=None,omni_root=None):
    from knowledge_consumption import runtime
    if profile.get('source_kind')!='local' or not profile['knowledge']:raise ValueError('knowledge-enabled local profile required')
    if mode not in ('cpu','gpu') or not isinstance(backends,list) or len(set(backends))!=len(backends) or not set(backends)<=set(profile['asr_backends']):raise ValueError('invalid mode/backend set')
    if mode=='cpu' and (backends or gpu_root or omni_root) or mode=='gpu' and (not gpu_root or bool(omni_root)!=('omni' in backends)):raise ValueError('invalid model roots')
    ordered=u.validated_manifest(manifest,profile)
    if not isinstance(expected,dict) or not 1<=len(expected)<=50 or set(expected)!={r['id'] for r in ordered} or any(not valid_hash(h) for h in expected.values()) or len(set(expected.values()))!=len(expected):raise ValueError('exact distinct content selection required')
    k=runtime.load()
    from knowledge_consumption import request_plan
    request_plan.require_ready(request_plan.plan(k,profile,mode,backends))
    config=u.plan_config(types.SimpleNamespace(mode=mode,asr=backends,profile=profile,knowledge=k,gpu_root=gpu_root,omni_root=omni_root))
    return u.identity('plan',config),config

def main():
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for n in ('runtime','profile','profile-sha256','manifest','manifest-sha256','expected','expected-sha256','root','out','date'):a.add_argument('--'+n,required=True)
    a.add_argument('--mode',choices=['cpu','gpu'],required=True);a.add_argument('--asr',nargs='*',choices=['whisper','omni'],default=[]);a.add_argument('--gpu-root',type=P);a.add_argument('--omni-root',type=P)
    x=a.parse_args();rt=P(x.runtime).resolve()
    if digest(rt/'SHA256SUMS')!=EXECUTION_MANIFEST:raise ValueError('exact local runtime required')
    u=load_runtime(rt);import local_source as local
    paths={n:P(getattr(x,n)).resolve() for n in ('profile','manifest','expected')}
    pins={n:getattr(x,n+'_sha256') for n in paths}
    data={n:pinned(p,pins[n]) for n,p in paths.items()}
    profile=u.lp.validate(data['profile']);root=P(x.root).resolve();private_root(root,local.root_path(profile));out=fresh_output(root,x.out)
    u.guard(root,x.date,False,profile)
    plan_id,cfg=plan(u,profile,data['manifest'],data['expected'],x.mode,x.asr,x.gpu_root.resolve() if x.gpu_root else None,x.omni_root.resolve() if x.omni_root else None)
    if any(digest(p)!=pins[n] for n,p in paths.items()):raise ValueError('input drift')
    receipt=publish(root,out,{'plan.private.json':{'plan_identity':plan_id,'config':cfg,'input_sha256':pins,'runtime_manifest':EXECUTION_MANIFEST,'selected_sources':len(data['expected'])}},{'status':'LOCAL_PLAN_PREPARED_NOT_EXECUTION_ADMISSION','plan_identity':plan_id,'selected_sources':len(data['expected'])})
    print(json.dumps({'status':receipt['status'],'plan_identity':plan_id,'selected_sources':receipt['selected_sources'],'receipt_sha256':digest(out/'receipt.private.json')},sort_keys=True))
if __name__=='__main__':main()
