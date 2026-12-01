"""Prospective child probe; no dispatch or admission mechanism.
Only execute model arms after exact plan/script approval and external
foreground resource supervision. This program does not confer approval.
Synthetic fixture pins fixed by the independently reviewed plan.
"""
import argparse,hashlib,json,os,pathlib,sys,time
from demucs_resident import sha,require,run_native,qualified_callbacks
from omni_resident import verify_assets,load_omni,infer
P=pathlib.Path
MANIFEST='335e10584c50181436426fd203020f6477823c35f6269c489a077b4d753c46fc'
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def load_inputs(root,kind):
    root=P(root).resolve();p=root/'manifest.json'
    require(sha(p)==MANIFEST,'exact fixture manifest')
    x=json.loads(p.read_text());rows=[r for r in x['files'] if r['kind']==kind]
    require(len(rows)==2,'fixture count')
    out=[]
    for r in rows:
        p=root/r['file']
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root) and p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],'fixture pin')
        out.append({'path':str(p),'sha256':r['sha256']})
    return out
def compare(reports):
    require(len(reports)==3,'one resident, two isolated reports')
    resident=[r for r in reports if r.get('arm')=='resident']
    isolated=[r for r in reports if r.get('arm')=='isolated']
    require(len(resident)==1 and len(isolated)==2,'arm layout')
    b=resident[0];require(b['kind'] in ('omni','demucs'),'model kind')
    require(all(r.get('status')=='DONE' and r.get('kind')==b['kind'] and r.get('plan_sha256')==b['plan_sha256'] and r.get('fixture_manifest_sha256')==MANIFEST and r.get('acceptedClaims')==0 and r.get('runtime')==b['runtime'] for r in reports),'receipt identity')
    require(len(b['tracks'])==2 and all(len(r['tracks'])==1 for r in isolated),'track layout')
    a=[r['tracks'][0] for r in isolated];key=lambda t:t['input_sha256']
    require(len({key(t) for t in a})==2,'distinct inputs')
    require(sorted(a,key=key)==sorted(b['tracks'],key=key),'complete payload or stem drift')
    require(all(type(r['wall_ns']) is int and r['wall_ns']>0 for r in reports),'timing')
    return {'status':'PAIRED_EXACT','kind':b['kind'],'tracks':2,'isolated_internal_wall_ns':sum(r['wall_ns'] for r in isolated),'resident_internal_wall_ns':b['wall_ns'],'acceptedClaims':0,'scope':'SYNTHETIC_PAIR_ONLY_EXTERNAL_TIMING_SEPARATE'}
def run(x):
    # The caller must independently authorize exact plan/code, source and
    # runtime; pin checks here are not a permission or scheduling system.
    plan=json.loads(x.plan.read_text());require(sha(x.plan)==x.plan_sha,'plan pin')
    require(plan['format']=='gpu-residency-prospective/1' and plan['fixture_manifest_sha256']==MANIFEST,'plan schema')
    kind=x.kind;cfg=plan['models'][kind];root=x.model_root.resolve();producer=x.producer.resolve()
    require(x.arm=='resident' and x.selection=='both' or x.arm=='isolated' and x.selection in ('a','b'),'arm selection')
    require(sha(sys.executable)==plan['python_sha256'] and sha(producer/'workers.py')==plan['worker_sha256'],'worker/interpreter pin')
    for name,h in plan['scripts'].items():require(sha(P(__file__).with_name(name))==h,'adapter code drift')
    require(not x.out.exists() and x.out.parent.is_dir() and x.out.parent.stat().st_mode&0o077==0,'fresh private output')
    tracks=load_inputs(x.fixtures,kind)
    if x.selection!='both':tracks=[tracks[0 if x.selection=='a' else 1]]
    x.out.mkdir(mode=0o700)
    sys.path.insert(0,str(producer))
    import workers
    require(P(workers.__file__).resolve()==producer/'workers.py','worker import')
    t0=time.perf_counter_ns()
    torch=workers.check_gpu();torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats()
    if kind=='omni':
        require(sha(root/'asset-cards/local.yaml')==cfg['local_card_sha256'],'card pin')
        verify_assets(root,cfg['receipt_sha256'])
        import soundfile as sf
        if x.arm=='resident':model=load_omni(root,cfg['receipt_sha256'])
        rows=[]
        for i,t in enumerate(tracks):
            src=P(t['path']);dst=x.out/f'result-{i}.json'
            if x.arm=='isolated':z=workers.omni(root,src,dst,'my')
            else:z=infer(model,sf,src,dst,'mya_Mymr',t['sha256'])
            require(sha(src)==t['sha256'],'source drift')
            dst.write_text(canonical(z));rows.append({'input_sha256':t['sha256'],'payload_sha256':digest(z)})
        verify_assets(root,cfg['receipt_sha256'])
        require(sha(root/'asset-cards/local.yaml')==cfg['local_card_sha256'],'card drift')
    else:
        require(sha(root/'gpu_pipeline.py')==cfg['verifier_sha256'],'verifier pin')
        verify,invoke=qualified_callbacks(root,cfg['receipt_sha256'],plan['worker_sha256'],producer)
        rows=run_native(root,x.out/'stems',tracks,verify,invoke)['tracks']
        require(sha(root/'gpu_pipeline.py')==cfg['verifier_sha256'],'verifier drift')
    torch.cuda.synchronize()
    require(sha(producer/'workers.py')==plan['worker_sha256'] and sha(x.plan)==x.plan_sha,'plan or worker drift')
    r={'status':'DONE','kind':kind,'arm':x.arm,'plan_sha256':x.plan_sha,'fixture_manifest_sha256':MANIFEST,'runtime':{'worker_sha256':plan['worker_sha256'],'python_sha256':plan['python_sha256'],'model_receipt_sha256':cfg['receipt_sha256']},'tracks':rows,'wall_ns':time.perf_counter_ns()-t0,'cuda_peak_allocated_bytes':torch.cuda.max_memory_allocated(),'cuda_peak_reserved_bytes':torch.cuda.max_memory_reserved(),'acceptedClaims':0}
    (x.out/'report.json').write_text(canonical(r));print(digest(r))
def main():
    os.umask(0o077);a=argparse.ArgumentParser();sub=a.add_subparsers(dest='action',required=True)
    p=sub.add_parser('compare');p.add_argument('reports',nargs=3,type=P)
    p=sub.add_parser('arm');p.add_argument('--kind',choices=('omni','demucs'),required=True);p.add_argument('--arm',choices=('isolated','resident'),required=True);p.add_argument('--selection',choices=('a','b','both'),required=True)
    for k in ('plan','model-root','producer','fixtures','out'):p.add_argument('--'+k,type=P,required=True)
    p.add_argument('--plan-sha',required=True)
    x=a.parse_args()
    if x.action=='compare':print(canonical(compare([json.loads(p.read_text()) for p in x.reports])))
    else:run(x)
if __name__=='__main__':main()
