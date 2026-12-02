"""Track orchestration and CLI for the shared CPU candidate.

    python shared_pipeline/candidate.py --root ROOT --db DB --source-id ID \
        --source PATH --expected-sha SHA256 --profile profiles/my.json \
        [--pipeline-dir DIR] [--pins pins.json] [--day YYYY-MM-DD] [--out receipt.json]

Exit 0 only when the completion row was written or already intact with every
stage replayed. There is no legacy fallback: any failure exits non-zero, leaves
no completion row and is reported in the receipt.
"""
if __name__=='__main__' and __package__ in (None,''):
    # Direct script invocation: import the package properly so relative imports
    # and the pinned producer path resolve, then run the CLI.
    import sys as _sys,pathlib as _p;_sys.path.insert(0,str(_p.Path(__file__).resolve().parent.parent))
    import shared_pipeline.candidate as _m;_m.main();raise SystemExit(0)
import argparse,json,os,pathlib,resource,shutil,sys,tempfile,time
HERE=pathlib.Path(__file__).resolve().parent;PIPELINE=HERE.parent
if str(PIPELINE) not in sys.path:sys.path.insert(0,str(PIPELINE))
import language_profile as lp
from knowledge_consumption import runtime as kr,integrity
from .contracts import STAGES,RECIPE,STANDARD_DURATION,DURATION_PROFILES,duration_profile,Reject,canonical,digest
from .runtime import Runtime
from .context import SourceSnapshot,DecodeContext,SharedFeatureContext
from .analyses import acoustic,harmony_structure,production
from .publication import open_db,stage_inputs,measurement_set,publish,complete,replay
P=pathlib.Path
def guard(root,day,profile):
    if shutil.disk_usage(root).free<12*1024**3:raise Reject('DISK_GUARD')
    if not lp.open_window(profile,day):raise Reject('WINDOW_CLOSED')
def memory():
    """Process peaks plus the enclosing cgroup's counters when the run is
    supervised by a transient unit (limits.sh / v100_lease.sh)."""
    out={'ru_maxrss_self_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'ru_maxrss_children_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
    try:
        rel=open('/proc/self/cgroup').read().strip().split('::',1)[1].lstrip('/');cg=P('/sys/fs/cgroup')/rel
        for k in ('memory.peak','memory.max','memory.current','pids.peak','pids.max','cpu.stat'):
            if (cg/k).is_file():out['cgroup_'+k.replace('.','_')]=(cg/k).read_text().strip()[:400]
    except Exception:pass
    return out
def build_plan(profile,runtime,duration=STANDARD_DURATION):
    d=duration_profile(duration)
    # Whole-track computation at any duration; the profile only bounds input,
    # retained arrays and external limits, and is part of the plan identity.
    return {'format':'shared-cpu-plan/2','profile':digest(profile),'runtime':runtime.identity,'recipe':RECIPE,'code':runtime.manifest['candidate_code'],'stages':list(STAGES),'limits':d['limits'],'max_seconds':d['max_seconds'],'max_bytes':d['max_bytes'],'duration_profile':d['name']}
def run_track(root,db_path,source_id,src,expected_sha,profile,day,pipeline_dir=PIPELINE,pins=None,hooks=None,work=None,duration=STANDARD_DURATION):
    """One bounded track. ``hooks`` (test harness only) may define
    after_stage(name,status) / before_verify() / before_complete()."""
    root=P(root);work=P(work or root/'work');work.mkdir(parents=True,exist_ok=True);t0=time.perf_counter_ns()
    d=duration_profile(duration)
    receipt={'format':'shared-cpu-track-receipt/1','status':'FAILED','source_id':source_id,'plan':None,'runtime':None,'code':None,'duration_profile':d['name'],'stages':{},'counts':{},'legacy_fallback':False,'hooks':type(hooks).__name__ if hooks else None}
    db=None;runtime=None
    try:
        # A runtime pin mismatch is a fail-closed rejection before any work: no ledger, no snapshot.
        runtime=Runtime(pipeline_dir,pins);plan=build_plan(profile,runtime,duration);plan_id=digest(plan)
        receipt.update({'plan':plan_id,'runtime':runtime.identity,'code':runtime.manifest['candidate_code']})
        guard(root,day,profile);db=open_db(db_path)
        with tempfile.TemporaryDirectory(prefix='shared-',dir=work) as td:
            snap=SourceSnapshot(src,td,expected_sha,d['max_bytes']);h=snap.sha256;receipt['content_sha256']=h;receipt['source_size']=snap.size
            with db:integrity.bind_source(db,source_id,h)
            integrity.check_content_sources(db,h)
            dec=DecodeContext(snap,runtime,duration=duration);ctx=SharedFeatureContext(dec)
            context={'format':'shared-cpu-context/1','plan':plan_id,'content_sha256':h,'source_size':snap.size,'source_audio':dec.meta,'stream_exact':dec.stream_exact}
            ctx_id=digest(context);receipt['context']=ctx_id;receipt['source_audio']=dec.meta
            inputs=stage_inputs(plan_id,ctx_id,runtime);code=runtime.manifest['candidate_code'];measured={}
            receipt['snapshot_probe_decode_ns']=time.perf_counter_ns()-t0
            for name,fn in (('acoustic',acoustic),('harmony_structure',harmony_structure),('production',production)):
                def validate(out,_n=name):
                    kr.validate_observation(_n,out,profile,dec.meta['duration_s'],None,dec.meta);kr.observation.validate_cross(_n,out,measured)
                t=time.perf_counter_ns();out,r=publish(db,source_id,h,name,inputs,code,lambda f=fn:f(ctx),validate)
                r['ns']=time.perf_counter_ns()-t;receipt['stages'][name]=r;measured[name]={'identity':r['identity'],'payload':out}
                if hooks:hooks.after_stage(name,r['status'])
            dec.finish()
            receipt['counts']=dict(dec.counts)|dict(ctx.counts);receipt['retained_array_bytes']=dec.retained_bytes;receipt['retained_budget_bytes']=dec.budget;receipt['max_buffered_decode_bytes']=dec.max_buffered_bytes
            if hooks:hooks.before_verify()
        snap.verify_original();runtime.verify()
        if hooks:hooks.before_complete()
        receipt['measurement']=measurement_set(receipt['stages'])
        receipt['completion']=complete(db,source_id,plan_id,h,ctx_id,receipt['measurement'])
        receipt['status']='DONE'
    except Reject as e:receipt['error']={'type':'Reject','code':e.code,'detail':e.detail}
    except Exception as e:receipt['error']={'type':type(e).__name__,'message':str(e)[:300]}
    finally:
        if db:db.close()
        receipt['wall_ns']=time.perf_counter_ns()-t0;receipt['memory']=memory()
    return receipt
def verify_replay(db_path,source_id,profile,day,pipeline_dir=PIPELINE,pins=None,src=None,work=None,duration=STANDARD_DURATION):
    """Replay a stored completion from the ledger alone (no decode)."""
    runtime=Runtime(pipeline_dir,pins);plan_id=digest(build_plan(profile,runtime,duration))
    db=open_db(db_path)
    try:
        def inputs_for(ctx_id):return stage_inputs(plan_id,ctx_id,runtime)
        return replay(db,source_id,plan_id,runtime.manifest['candidate_code'],inputs_for)
    finally:db.close()
def main():
    os.umask(0o077);a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--db',type=P,required=True);a.add_argument('--source-id',required=True)
    a.add_argument('--source',type=P,required=True);a.add_argument('--expected-sha');a.add_argument('--profile',type=P,required=True);a.add_argument('--pipeline-dir',type=P,default=PIPELINE)
    a.add_argument('--pins',type=P);a.add_argument('--day');a.add_argument('--out',type=P);a.add_argument('--verify-only',action='store_true');a.add_argument('--duration-profile',default=STANDARD_DURATION,choices=tuple(DURATION_PROFILES));x=a.parse_args()
    profile=lp.load(x.profile);pins=json.loads(x.pins.read_text()) if x.pins else None
    r=verify_replay(x.db,x.source_id,profile,x.day,x.pipeline_dir,pins,duration=x.duration_profile) if x.verify_only else run_track(x.root,x.db,x.source_id,x.source,x.expected_sha,profile,x.day,x.pipeline_dir,pins,duration=x.duration_profile)
    text=canonical(r)
    if x.out:
        tmp=x.out.with_suffix('.part');tmp.write_text(text,encoding='utf-8');os.replace(tmp,x.out)
    print(text);raise SystemExit(0 if r.get('status','DONE')=='DONE' else 2)
if __name__=='__main__':main()
