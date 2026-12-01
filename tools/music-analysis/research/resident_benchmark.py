"""Compare process-per-track and resident CPU execution, not algorithm variants.
Run each arm under separate identical external bounds; no GPU dispatch here.
Synthetic-only plan is prepared by operator; this script cannot authenticate
whether audio is synthetic. Keep plan/paths/receipts private.
"""
import argparse,json,os,pathlib,subprocess,sys,time,statistics
from resident_cpu_batch import load_plan,digest,canonical,require,save,STAGES
P=pathlib.Path
def measure(plan_path,plan_sha,profile,pipeline_dir,candidate_parent,root,arm,day=None):
    plan=load_plan(plan_path,plan_sha)
    require(arm in ('isolated','resident'),'arm')
    require(not root.exists() and root.parent.is_dir() and root.parent.stat().st_mode&0o077==0,'fresh private root')
    root.mkdir(mode=0o700)
    result={'format':'resident-cpu-benchmark-arm/1','status':'INCOMPLETE','arm':arm,'plan_sha256':plan_sha,'runner_sha256':digest(P(__file__).with_name('resident_cpu_batch.py')),'tracks':[],'calls':[]}
    out=root/'arm.json';save(out,result)
    groups=[plan['tracks']] if arm=='resident' else [[x] for x in plan['tracks']]
    t0=time.perf_counter_ns()
    for i,group in enumerate(groups):
        pp=root/f'plan-{i}.json';save(pp,plan|{'tracks':group})
        subroot=root/f'call-{i}'
        args=[sys.executable,'-B',str(P(__file__).with_name('resident_cpu_batch.py')),'--plan',str(pp),'--plan-sha',digest(pp),'--profile',str(profile),'--pipeline-dir',str(pipeline_dir),'--candidate-parent',str(candidate_parent),'--root',str(subroot)]
        if day:args.extend(['--day',day])
        t=time.perf_counter_ns()
        # Outer foreground unit must bound the whole process tree. No stdout
        # or stderr from private track receipts is copied into public output.
        cp=subprocess.run(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        wall=time.perf_counter_ns()-t
        path=subroot/'batch-receipt.json'
        call={'wall_ns':wall,'returncode':cp.returncode,'receipt_sha256':digest(path) if path.is_file() else None}
        result['calls'].append(call)
        if cp.returncode or not path.is_file():
            result['status']='HOLD_FAILED';save(out,result);return result
        r=json.loads(path.read_text())
        if r.get('status')!='DONE' or r.get('plan_sha256')!=digest(pp) or len(r.get('tracks',[]))!=len(group):
            result['status']='HOLD_FAILED';save(out,result);return result
        for t,row in zip(group,r['tracks']):
            require(row['pass'] is True and row['source_sha256']==t['sha256'] and row['source_id']==t['source_id'],'track binding')
            z=row['receipt'];v=row['replay']
            require(z['measurement']==v['measurement'] and z['code']==plan['candidate_code'] and z['runtime']==plan['runtime_identity'],'receipt binding')
            result['tracks'].append({'source_id':t['source_id'],'sha256':t['sha256'],'runtime':z['runtime'],'code':z['code'],'measurement':z['measurement'],'context':z['context'],'stages':{k:{'identity':z['stages'][k]['identity'],'payload_sha256':z['stages'][k]['payload_sha256']} for k in sorted(STAGES)},'counts':z['counts']})
        save(out,result)
    result['process_wall_ns']=sum(x['wall_ns'] for x in result['calls']);result['arm_wall_ns']=time.perf_counter_ns()-t0
    result['status']='DONE';save(out,result);return result
def compare(paths):
    arms=[json.loads(P(p).read_text()) for p in paths]
    require(len(arms)==2 and {x['arm'] for x in arms}=={'isolated','resident'} and all(x['status']=='DONE' for x in arms),'both arms complete')
    a,b=sorted(arms,key=lambda x:x['arm'])
    require(a['plan_sha256']==b['plan_sha256'] and a['runner_sha256']==b['runner_sha256'],'exact plan and runner')
    require(len(a['tracks'])==len(b['tracks'])>0 and len(a['calls'])==len(a['tracks']) and len(b['calls'])==1,'process counts')
    require(all(type(x['arm_wall_ns']) is int and x['arm_wall_ns']>0 for x in arms),'timing')
    require(a['tracks']==b['tracks'],'current complete track identity/payload/measurement/count mismatch')
    return {'status':'PAIRED_EXACT','tracks':len(a['tracks']),'isolated_wall_ns':a['arm_wall_ns'],'resident_wall_ns':b['arm_wall_ns'],'isolated_process_wall_ns':a['process_wall_ns'],'resident_process_wall_ns':b['process_wall_ns'],'ratio':a['arm_wall_ns']/b['arm_wall_ns'],'scope':'ONE_PAIRED_CPU_BATCH_ONLY','acceptedClaims':0}
def main():
    os.umask(0o077);a=argparse.ArgumentParser();sub=a.add_subparsers(dest='action',required=True)
    p=sub.add_parser('arm')
    for k in ('plan','profile','pipeline-dir','candidate-parent','root'):p.add_argument('--'+k,type=P,required=True)
    p.add_argument('--plan-sha',required=True);p.add_argument('--arm',choices=('resident','isolated'),required=True);p.add_argument('--day')
    p=sub.add_parser('compare');p.add_argument('reports',nargs=2,type=P)
    x=a.parse_args()
    if x.action=='compare':print(canonical(compare(x.reports)));return
    require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','CPU only')
    r=measure(x.plan,x.plan_sha,x.profile,x.pipeline_dir,x.candidate_parent,x.root,x.arm,x.day)
    print(canonical({'status':r['status'],'tracks':len(r['tracks']),'arm_sha256':digest(x.root/'arm.json')}))
    raise SystemExit(0 if r['status']=='DONE' else 2)
if __name__=='__main__':main()
