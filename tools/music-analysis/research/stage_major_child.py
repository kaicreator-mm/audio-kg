"""Phase child entry for a future exact admitted integrated experiment.
No dispatch, network fetch, fallback or permission decision. The external
operator must authorize the exact config/request and supervise the child.
"""
import argparse,os,pathlib,sys,subprocess,time
from stage_major import PHASES,STEMS,artifact,canonical,digest,read_json,require,sha
from stage_major_cpu import write,prepare,stem_cpu,cpu_phase,finalize_phase
P=pathlib.Path
def pinned(path,h):
    require(sha(path)==h,'file pin: '+P(path).name)
    return read_json(path)
def check_files(base,pins):
    for n,h in pins.items():
        p=base/n
        require(p.resolve().is_relative_to(base.resolve()) and p.is_file() and sha(p)==h,'file drift: '+n)
def baseline_cpu(root,work,inputs,profile,features,kr,runtime):
    outputs={}
    for sid,refs in inputs.items():
        src=root/refs['source']['path'];meta=refs['source']['pcm'];dur=meta['frames']/meta['rate']
        d=work/sid;d.mkdir(mode=0o700);outputs[sid]={};measured={}
        for k,fn in [('acoustic',features.basic),('harmony_structure',features.harmonic_structure),('production',features.production)]:
            z=fn(src);source_meta=z['source_audio'] if k=='acoustic' else measured['acoustic']['payload']['source_audio']
            kr.validate_observation(k,z,profile,dur,source_meta=source_meta);kr.observation.validate_cross(k,z,measured)
            measured[k]={'payload':z};outputs[sid][k]=write(d/(k+'.json'),z)
    return {'runtime':runtime,'outputs':outputs}
def baseline_gpu(root,work,inputs,phase,producer,model_root,python,language,runtime,invoke):
    """Original worker invocation per input, no reuse or omitted work."""
    role='separation_input' if phase=='demucs' else 'vocal16'
    outputs={}
    for sid,refs in inputs.items():
        src=root/refs[role]['path'];require(artifact(src,role,root)==refs[role],'input drift')
        d=work/sid;d.mkdir(mode=0o700)
        dst=d/'separated' if phase=='demucs' else d/'raw.json'
        invoke([str(python),str(producer/'workers.py'),'separate' if phase=='demucs' else phase,str(model_root),str(src),str(dst),'--language',language])
        require(artifact(src,role,root)==refs[role],'input drift')
        if phase=='demucs':
            outputs[sid]={k:str(dst/'955717e8'/src.stem/(k+'.wav')) for k in STEMS}
        else:
            z=read_json(dst);p=d/'canonical.json';outputs[sid]={'asr_'+phase+'_raw':write(p,z)}
    return {'runtime':runtime,'outputs':outputs}
def run_child(req_path,req_sha,config_path,config_sha,root,work,arm):
    r=pinned(req_path,req_sha);cfg=pinned(config_path,config_sha)
    require(arm in ('stage-major','original-isolated') and cfg['format']=='stage-major-runtime/1','config')
    require(r['arm']==arm and r['config_sha256']==config_sha,'arm/config mismatch')
    name=r['phase'];require(r['runtime']==digest({'config':config_sha,'phase':name}) and r['code_sha256']==cfg['scripts']['stage_major_child.py'],'runtime/code binding')
    require(root.is_dir() and work.resolve().is_relative_to(root.resolve()) and work.stat().st_mode&0o077==0,'private work')
    needs,outputs=next((n,o) for p,n,o in PHASES if p==name)
    inputs=r['inputs'];require(list(inputs)==['synthetic-a','synthetic-b'],'track order')
    for refs in inputs.values():
        require(set(refs)==set(needs),'input roles')
        for k,a in refs.items():require(artifact(root/a['path'],k,root)==a,'input drift')
    producer=P(cfg['producer']);candidate=P(cfg['candidate_parent']);profile_path=P(cfg['profile'])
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
    verify()
    import shutil
    require(P(shutil.which('ffmpeg')).resolve()==P(cfg['ffmpeg']).resolve(),'FFmpeg PATH drift')
    sys.path[:0]=[str(producer),str(candidate)]
    import language_profile as lp
    require(P(lp.__file__).resolve()==producer.resolve()/'language_profile.py','profile import')
    profile=lp.load(profile_path);require(profile['language']=='my' and set(profile['asr_backends'])=={'omni','whisper'} and lp.open_window(profile,cfg['day']),'profile scope/window')
    runtime=r['runtime'];t0=time.perf_counter_ns()
    if gpu:
        from stage_major_gpu import demucs_phase,omni_phase,whisper_phase,qualified_whisper
        import workers
        require(P(workers.__file__).resolve()==producer.resolve()/'workers.py','worker import')
        mr=P(env['root'])
        if arm=='original-isolated':
            def invoke(args):
                # Entire child tree must be externally supervised. Original
                # worker entry and separate process per track; no retries.
                subprocess.run(args,check=True,timeout=300,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            z=baseline_gpu(root,work,inputs,name,producer,mr,python,profile['language'],runtime,invoke)
        elif name=='demucs':
            from demucs_resident import qualified_callbacks
            v,i=qualified_callbacks(mr,env['files']['model-receipt.json'],cfg['producer_files']['workers.py'],producer)
            z=demucs_phase(root,work,inputs,mr,v,i,runtime)
        elif name=='omni':
            import soundfile as sf
            from omni_resident import verify_assets,load_omni,infer
            z=omni_phase(root,work,inputs,mr,env['files']['omni-receipt.json'],env['files']['asset-cards/local.yaml'],lp.LANGUAGES['my'][1],runtime,verify_assets,load_omni,infer,sf)
        else:
            v,l=qualified_whisper(mr,env['files']['model-receipt.json'],producer,cfg['producer_files']['workers.py'],env['files']['gpu_pipeline.py'])
            z=whisper_phase(root,work,inputs,lp.LANGUAGES['my'][0],runtime,v,l)
    else:
        import features,unified
        from knowledge_consumption import runtime as kr
        require(P(features.__file__).resolve()==producer.resolve()/'features.py' and P(unified.__file__).resolve()==producer.resolve()/'unified.py','CPU imports')
        ff=P(cfg['ffmpeg']);fh=cfg['cpu_pins']['ffmpeg_sha256']
        if name=='cpu':
            if arm=='stage-major':
                from shared_pipeline import candidate as cp
                require(P(cp.__file__).resolve()==candidate.resolve()/'shared_pipeline/candidate.py','candidate import')
                z=cpu_phase(root,work,inputs,profile,cfg['day'],producer,cfg['cpu_pins'],cfg['cpu_runtime'],cfg['candidate_code'])
                # The CPU candidate receipt runtime is its existing identity;
                # outer phase runtime includes exact child config.
                z['runtime']=runtime
            else:z=baseline_cpu(root,work,inputs,profile,features,kr,runtime)
        elif name=='prepare':z=prepare(root,work,inputs,ff,fh,runtime)
        elif name=='stem_cpu':z=stem_cpu(root,work,inputs,ff,fh,runtime,features)
        elif name=='finalize':z=finalize_phase(root,work,inputs,profile,features,unified,kr,runtime)
        else:raise ValueError('phase')
    verify();require(z['runtime']==runtime and set(z['outputs'])==set(inputs),'output coverage')
    out={}
    for sid,refs in z['outputs'].items():
        require(set(refs)==set(outputs),'output roles')
        out[sid]={}
        for role,p in refs.items():
            p=P(p);require(p.resolve().is_relative_to(work.resolve()),'output location')
            out[sid][role]=artifact(p,role,root)
    for refs in inputs.values():
        for k,a in refs.items():require(artifact(root/a['path'],k,root)==a,'post phase drift')
    write(work/'child-result.json',{'request_sha256':req_sha,'runtime':runtime,'outputs':out})
    return time.perf_counter_ns()-t0
def main():
    os.umask(0o077);p=argparse.ArgumentParser()
    for k in ('request','config','root','work'):p.add_argument('--'+k,type=P,required=True)
    p.add_argument('--request-sha',required=True);p.add_argument('--config-sha',required=True);p.add_argument('--arm',choices=('stage-major','original-isolated'),required=True)
    a=p.parse_args();elapsed=run_child(a.request,a.request_sha,a.config,a.config_sha,a.root,a.work,a.arm)
    print(canonical({'status':'CHILD_OUTPUT_WRITTEN','wall_ns':elapsed,'result_sha256':sha(a.work/'child-result.json')}))
if __name__=='__main__':main()
