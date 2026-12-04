"""Phase child entry for the exact admitted integrated experiment.
No dispatch, network fetch, fallback or permission decision. The external
operator must authorize the exact config/request and supervise the child.
R23: baseline workers keep their logs and per-process wall time; the child
writes a timing sidecar next to its strict result receipt.
"""
import argparse,os,pathlib,sys,subprocess,time
from stage_major import PHASES,STEMS,artifact,canonical,digest,read_json,require,sha,track_ids_ok
from stage_major_cpu import write,record,prepare,stem_cpu,cpu_phase,finalize_phase,source_duration
P=pathlib.Path
def pinned(path,h):
    require(sha(path)==h,'file pin: '+P(path).name)
    return read_json(path)
def check_files(base,pins):
    for n,h in pins.items():
        p=base/n
        require(p.resolve().is_relative_to(base.resolve()) and p.is_file() and sha(p)==h,'file drift: '+n)
def baseline_cpu(root,work,inputs,profile,features,kr,runtime,timing=None):
    outputs={};per={}
    for sid,refs in inputs.items():
        src=root/refs['source']['path'];dur=source_duration(root,refs,__import__('acoustic').probe)   # admitted original bytes: the producer's own probe, as unified.track does
        d=work/sid;d.mkdir(mode=0o700);outputs[sid]={};measured={};ns={}
        for k,fn in [('acoustic',features.basic),('harmony_structure',features.harmonic_structure),('production',features.production)]:
            t=time.perf_counter_ns();z=fn(src);compute=time.perf_counter_ns()-t
            source_meta=z['source_audio'] if k=='acoustic' else measured['acoustic']['payload']['source_audio']
            kr.validate_observation(k,z,profile,dur,source_meta=source_meta);kr.observation.validate_cross(k,z,measured)
            measured[k]={'payload':z};outputs[sid][k]=write(d/(k+'.json'),z)
            ns[k]={'compute_ns':compute,'compute_validate_write_ns':time.perf_counter_ns()-t}
        per[sid]=ns
    record(timing,phase='cpu',tracks=per)
    return {'runtime':runtime,'outputs':outputs}
def baseline_gpu(root,work,inputs,phase,producer,model_root,python,language,runtime,invoke,timing=None,max_seconds=120,max_bytes=64*1024**2):
    """Original worker invocation per input, no reuse or omitted work.
    One original process and model load per track; the original worker
    reports no internal load/inference split, so none is derived."""
    role='separation_input' if phase=='demucs' else 'vocal16'
    outputs={};calls=[]
    for sid,refs in inputs.items():
        src=root/refs[role]['path'];require(artifact(src,role,root,max_seconds,max_bytes)==refs[role],'input drift')
        d=work/sid;d.mkdir(mode=0o700)
        dst=d/'separated' if phase=='demucs' else d/'raw.json'
        t=time.perf_counter_ns();invoke([str(python),str(producer/'workers.py'),'separate' if phase=='demucs' else phase,str(model_root),str(src),str(dst),'--language',language],d/'worker.log')
        calls.append({'track':sid,'worker_wall_ns':time.perf_counter_ns()-t,'model_loads':1})
        require(artifact(src,role,root,max_seconds,max_bytes)==refs[role],'input drift')
        if phase=='demucs':
            outputs[sid]={k:str(dst/'955717e8'/src.stem/(k+'.wav')) for k in STEMS}
        else:
            z=read_json(dst);p=d/'canonical.json';outputs[sid]={'asr_'+phase+'_raw':write(p,z)}
    record(timing,phase=phase,tracks=[c['track'] for c in calls],model_load_count=len(calls),worker_calls=calls,model_load_ns=None,infer_ns=None,internal_split_reason='ORIGINAL_WORKER_PROCESS_HAS_NO_INTERNAL_TIMING')
    return {'runtime':runtime,'outputs':outputs}
def run_child(req_path,req_sha,config_path,config_sha,root,work,arm):
    r=pinned(req_path,req_sha);cfg=pinned(config_path,config_sha)
    require(arm in ('stage-major','original-isolated') and cfg['format']=='stage-major-runtime/1','config')
    require(r['arm']==arm and r['config_sha256']==config_sha,'arm/config mismatch')
    name=r['phase'];require(r['runtime']==digest({'config':config_sha,'phase':name}) and r['code_sha256']==cfg['scripts']['stage_major_child.py'],'runtime/code binding')
    require(root.is_dir() and work.resolve().is_relative_to(root.resolve()) and work.stat().st_mode&0o077==0,'private work')
    needs,outputs=next((n,o) for p,n,o in PHASES if p==name)
    inputs=r['inputs'];require(track_ids_ok(list(inputs)),'track set/order');sp=r.get('source_pcm',True);require(type(sp) is bool,'source kind')
    d=r.get('duration',{'profile':'standard-120','max_seconds':120,'max_bytes':64*1024**2});ms,mb=d['max_seconds'],d['max_bytes']
    for refs in inputs.values():
        require(set(refs)==set(needs),'input roles')
        for k,a in refs.items():require(artifact(root/a['path'],k,root,ms,mb,sp)==a,'input drift')
    producer=P(cfg['producer']);candidate=P(cfg['candidate']);profile_path=P(cfg['profile'])
    model='omni' if name=='omni' else 'demucs_whisper'
    gpu=name in ('demucs','omni','whisper');env=cfg['gpu'][model] if gpu else cfg['cpu']
    python=P(env['python']);require(P(sys.executable).absolute()==python.absolute() and sha(python)==env['python_sha256'],'interpreter pin')
    require(os.environ.get('CUDA_VISIBLE_DEVICES')==('0' if gpu else ''),'device envelope')
    script_dir=P(__file__).resolve().parent
    def verify():
        require(sha(req_path)==req_sha and sha(config_path)==config_sha and sha(profile_path)==cfg['profile_sha256'],'request/config/profile drift')
        check_files(script_dir,cfg['scripts']);check_files(producer,cfg['producer_files'])
        require(sha(python)==env['python_sha256'],'interpreter drift')
        import importlib.metadata as md
        require(all(md.version(k)==v for k,v in env['packages'].items()),'package drift')
        if gpu:check_files(P(env['root']),env['files'])
        else:require(sha(P(cfg['ffmpeg']))==cfg['cpu_pins']['ffmpeg_sha256'],'ffmpeg drift')
    t0=time.perf_counter_ns();verify();tv=time.perf_counter_ns()
    import shutil
    require(P(shutil.which('ffmpeg')).resolve()==P(cfg['ffmpeg']).resolve(),'FFmpeg PATH drift')
    sys.path[:0]=[str(producer),str(candidate)]
    import language_profile as lp
    require(P(lp.__file__).resolve()==producer.resolve()/'language_profile.py','profile import')
    profile=lp.load(profile_path);require(profile['language']=='my' and set(profile['asr_backends'])=={'omni','whisper'} and lp.open_window(profile,cfg['day']),'profile scope/window')
    runtime=r['runtime'];acc={}   # measurement accumulator; never part of a result
    if gpu:
        from stage_major_gpu import demucs_phase,omni_phase,whisper_phase,qualified_whisper
        import workers
        require(P(workers.__file__).resolve()==producer.resolve()/'workers.py','worker import')
        mr=P(env['root'])
        if arm=='original-isolated':
            def invoke(args,log):
                # Entire child tree must be externally supervised. Original
                # worker entry and separate process per track; no retries.
                with open(log,'xb') as f:subprocess.run(args,check=True,timeout=300,stdout=f,stderr=subprocess.STDOUT)
            z=baseline_gpu(root,work,inputs,name,producer,mr,python,profile['language'],runtime,invoke,timing=acc,max_seconds=ms,max_bytes=mb)
        elif name=='demucs':
            from demucs_resident import qualified_callbacks
            v,i=qualified_callbacks(mr,env['files']['model-receipt.json'],cfg['producer_files']['workers.py'],producer)
            z=demucs_phase(root,work,inputs,mr,v,i,runtime,timing=acc,max_seconds=ms,max_bytes=mb,coordinate_runtime=env.get('coordinate_runtime'))
        elif name=='omni':
            import soundfile as sf
            from omni_resident import verify_assets,load_omni,infer
            z=omni_phase(root,work,inputs,mr,env['files']['omni-receipt.json'],env['files']['asset-cards/local.yaml'],lp.LANGUAGES['my'][1],runtime,verify_assets,load_omni,infer,sf,timing=acc,max_seconds=ms,max_bytes=mb)
        else:
            v,l=qualified_whisper(mr,env['files']['model-receipt.json'],producer,cfg['producer_files']['workers.py'],env['files']['gpu_pipeline.py'])
            z=whisper_phase(root,work,inputs,lp.LANGUAGES['my'][0],runtime,v,l,timing=acc,max_seconds=ms,max_bytes=mb)
    else:
        import features,unified
        from knowledge_consumption import runtime as kr
        require(P(features.__file__).resolve()==producer.resolve()/'features.py' and P(unified.__file__).resolve()==producer.resolve()/'unified.py','CPU imports')
        ff=P(cfg['ffmpeg']);fh=cfg['cpu_pins']['ffmpeg_sha256']
        if name=='cpu':
            if arm=='stage-major':
                from shared_pipeline import candidate as cp
                require(P(cp.__file__).resolve()==candidate.resolve()/'shared_pipeline/candidate.py','candidate import')
                z=cpu_phase(root,work,inputs,profile,cfg['day'],producer,cfg['cpu_pins'],cfg['cpu_runtime'],cfg['candidate_code'],d['profile'],acc)
                # The CPU candidate receipt runtime is its existing identity;
                # outer phase runtime includes exact child config.
                z['runtime']=runtime
            else:z=baseline_cpu(root,work,inputs,profile,features,kr,runtime,timing=acc)
        elif name=='prepare':z=prepare(root,work,inputs,ff,fh,runtime,timing=acc)
        elif name=='stem_cpu':z=stem_cpu(root,work,inputs,ff,fh,runtime,features,timing=acc)
        elif name=='finalize':z=finalize_phase(root,work,inputs,profile,features,unified,kr,runtime,timing=acc)
        else:raise ValueError('phase')
    tc=time.perf_counter_ns();verify();t1=time.perf_counter_ns()
    require(z['runtime']==runtime and set(z['outputs'])==set(inputs),'output coverage')
    out={}
    for sid,refs in z['outputs'].items():
        require(set(refs)==set(outputs),'output roles')
        out[sid]={}
        for role,p in refs.items():
            p=P(p);require(p.resolve().is_relative_to(work.resolve()),'output location')
            out[sid][role]=artifact(p,role,root,ms,mb)
    for refs in inputs.values():
        for k,a in refs.items():require(artifact(root/a['path'],k,root,ms,mb,sp)==a,'post phase drift')
    write(work/'child-result.json',{'request_sha256':req_sha,'runtime':runtime,'outputs':out})
    # Timing sidecar is measurement only: never part of the accepted receipt.
    import resource
    u=resource.getrusage(resource.RUSAGE_SELF);c=resource.getrusage(resource.RUSAGE_CHILDREN)
    write(work/'child-timing.json',{'phase':name,'arm':arm,'request_sha256':req_sha,'runtime':runtime,'verify_pre_ns':tv-t0,'phase_ns':tc-tv,'verify_post_ns':t1-tc,'wall_ns':time.perf_counter_ns()-t0,'cpu_self_s':u.ru_utime+u.ru_stime,'cpu_children_s':c.ru_utime+c.ru_stime,'ru_maxrss_self_kib':u.ru_maxrss,'ru_maxrss_children_kib':c.ru_maxrss,'result_sha256':sha(work/'child-result.json'),'phase_timing':acc})
    return time.perf_counter_ns()-t0
def main():
    os.umask(0o077);p=argparse.ArgumentParser()
    for k in ('request','config','root','work'):p.add_argument('--'+k,type=P,required=True)
    p.add_argument('--request-sha',required=True);p.add_argument('--config-sha',required=True);p.add_argument('--arm',choices=('stage-major','original-isolated'),required=True)
    a=p.parse_args();elapsed=run_child(a.request,a.request_sha,a.config,a.config_sha,a.root,a.work,a.arm)
    print(canonical({'status':'CHILD_OUTPUT_WRITTEN','wall_ns':elapsed,'result_sha256':sha(a.work/'child-result.json')}))
if __name__=='__main__':main()
