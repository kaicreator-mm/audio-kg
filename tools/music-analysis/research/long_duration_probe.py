"""CPU-only whole-song duration qualification (prospective; not an admission).

For each long synthetic source, run the CPU candidate with an explicit duration
profile and the original feature functions on the same bytes, and require
complete canonical payload equality for all three stages. Record wall, stage
time, peak RSS, the enclosing cgroup peak, retained arrays and buffered decode
bytes. Nothing is chunked or truncated. No GPU, no model, no accuracy claim;
the GPU phases at these durations are qualified by a separate sealed pipeline
run. Run it inside a bounded transient unit so the cgroup figures are real.
"""
import argparse,os,pathlib,resource,sys,time
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parent))
from stage_major import canonical,read_json,require,sha
def memory():
    out={'ru_maxrss_self_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    try:
        rel=P('/proc/self/cgroup').read_text().strip().split('::',1)[1].lstrip('/');cg=P('/sys/fs/cgroup')/rel
        for k in ('memory.peak','memory.max','pids.peak','pids.max','cpu.stat'):
            if (cg/k).is_file():out['cgroup_'+k.replace('.','_')]=(cg/k).read_text().strip()[:400]
    except Exception:pass
    return out
def main():
    os.umask(0o077);a=argparse.ArgumentParser();a.add_argument('--fixtures',type=P,required=True);a.add_argument('--profile',type=P,required=True);a.add_argument('--pipeline-dir',type=P,required=True);a.add_argument('--candidate-parent',type=P,required=True);a.add_argument('--duration',default='long-360');a.add_argument('--root',type=P,required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args()
    require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','CPU-only environment required')
    sys.path[:0]=[str(x.pipeline_dir.resolve()),str(x.candidate_parent.resolve())]
    from shared_pipeline import candidate as c
    from shared_pipeline.contracts import duration_profile
    from knowledge_consumption import integrity
    import language_profile as lp,features
    from knowledge_consumption import runtime as kr
    import stage_major_fixtures as f
    d=duration_profile(x.duration);profile=lp.load(x.profile);sources,msha=f.load(x.fixtures)
    root=x.root.resolve();require(root.parent.is_dir() and root.parent.stat().st_mode&0o077==0 and not root.exists(),'fresh private root');root.mkdir(mode=0o700)
    report={'format':'stage-major-duration-probe/1','status':'INCOMPLETE','duration_profile':d,'fixture_manifest_sha256':msha,'candidate_code':c.candidate_code() if hasattr(c,'candidate_code') else None,'cases':[],'acceptedClaims':0}
    out=x.out
    def save():out.write_text(canonical(report),encoding='utf-8')
    save()
    for sid,src in sources.items():
        h=sha(src);case=root/sid;db=case/'cpu.sqlite';before=memory()
        r=c.run_track(case,db,sid,src,h,profile,None,pipeline_dir=x.pipeline_dir,duration=x.duration)
        require(r['status']=='DONE' and r['duration_profile']==x.duration,'candidate run: '+str(r.get('error')))
        v=c.verify_replay(db,sid,profile,None,pipeline_dir=x.pipeline_dir,duration=x.duration)
        require(v['measurement']==r['measurement'] and v['content_sha256']==h,'replay')
        dur=r['source_audio']['duration_s'];measured={};orig={};ns={}
        for k,fn in (('acoustic',features.basic),('harmony_structure',features.harmonic_structure),('production',features.production)):
            t=time.perf_counter_ns();z=fn(src);ns[k]=time.perf_counter_ns()-t
            kr.validate_observation(k,z,profile,dur,source_meta=z['source_audio'] if k=='acoustic' else measured['acoustic']['payload']['source_audio']);kr.observation.validate_cross(k,z,measured)
            measured[k]={'payload':z};orig[k]=integrity.digest(z)
        after=memory()
        report['cases'].append({'id':sid,'content_sha256':h,'seconds':dur,'source_size':r['source_size'],'equal':all(orig[k]==r['stages'][k]['payload_sha256'] for k in orig),
            'payload_sha256':{k:r['stages'][k]['payload_sha256'] for k in orig},'candidate_wall_ns':r['wall_ns'],'candidate_stage_ns':{k:r['stages'][k]['ns'] for k in orig},'original_wall_ns':sum(ns.values()),'original_stage_ns':ns,
            'candidate_memory':r['memory'],'retained_array_bytes':r['retained_array_bytes'],'retained_budget_bytes':r['retained_budget_bytes'],'max_buffered_decode_bytes':r['max_buffered_decode_bytes'],'counts':r['counts'],
            'probe_memory_before':before,'probe_memory_after':after})
        save()
    report['status']='PASS' if all(c['equal'] for c in report['cases']) else 'FAIL';report['memory']=memory();save()
    print(canonical({'status':report['status'],'cases':[{k:c[k] for k in ('id','seconds','equal','candidate_wall_ns','original_wall_ns')} for c in report['cases']],'report':str(out),'report_sha256':sha(out)}))
    return 0 if report['status']=='PASS' else 2
if __name__=='__main__':raise SystemExit(main())
