"""Exact runtime config and plan generator for the stage-major candidate.

Runs on the target host under the qualified CPU interpreter. Every identity in
the config is computed from real bytes: executed scripts and producer files
must equal the blobs of the exact Git commit, model weights are rehashed
against their receipts, and the CPU runtime identity comes from the unchanged
candidate manifest. A nominal pin is never trusted. Sealing a config or plan
is not an execution admission.
"""
import argparse,hashlib,json,os,pathlib,re,shutil,subprocess,sys,time
P=pathlib.Path
sys.path.insert(0,str(P(__file__).resolve().parent))
from stage_major import PHASES,canonical,digest,read_json,require,sha,ishash
from stage_major_cpu import write
from stage_major_host import LOCK_ROLES
RESEARCH='tools/music-analysis/research';PRODUCER='pipelines/music-analysis'
SCRIPTS=('stage_major.py','stage_major_cpu.py','stage_major_gpu.py','stage_major_child.py','stage_major_boundary.py','stage_major_supervisor.py','stage_major_compare.py','stage_major_host.py','stage_major_run.py','stage_major_config.py','stage_major_fixtures.py','stage_major_admitted.py','stage_major_admitted_fetch.py','demucs_resident.py','omni_resident.py')
ARMS=('stage-major','original-isolated')
LIMIT_KEYS=('memory_max','memory_swap_max','tasks_max','runtime_max_us')
def git(worktree,*args):
    return subprocess.run(['git','-C',str(worktree),*args],check=True,capture_output=True,text=True,timeout=60).stdout.strip()
def isgit(x):return isinstance(x,str) and len(x)==40 and all(c in '0123456789abcdef' for c in x)
def git_identity(worktree,head,tree):
    require(isgit(head) and isgit(tree),'expected Git identity')
    require(git(worktree,'rev-parse','HEAD')==head and git(worktree,'rev-parse','HEAD^{tree}')==tree,'Git HEAD/TREE')
    require(git(worktree,'status','--porcelain','--untracked-files=no')=='','Git worktree has tracked modifications')
def bound_file(worktree,base,rel):
    """Real bytes must equal the exact commit's blob; a CRLF or edited checkout is refused."""
    base=P(base).resolve();inside=base.relative_to(worktree.resolve())
    require(not (base/rel).is_symlink(),'symlink refused: '+rel)
    h=sha(base/rel)
    with subprocess.Popen(['git','-C',str(worktree),'cat-file','blob','HEAD:'+str(inside/rel).replace('\\','/')],stdout=subprocess.PIPE) as p:
        g=hashlib.sha256()
        for b in iter(lambda:p.stdout.read(1<<20),b''):g.update(b)
        p.wait();require(p.returncode==0,'Git blob missing: '+rel)
    require(h==g.hexdigest(),'Git blob drift: '+str(inside/rel))
    return h
def check_limits(limits,where):
    require(isinstance(limits,dict) and set(limits)==set(LIMIT_KEYS) and all(type(v) is int for v in limits.values()) and limits['memory_swap_max']==0 and all(limits[k]>0 for k in ('memory_max','tasks_max','runtime_max_us')),where)
def check_spec(s):
    require(isinstance(s,dict) and set(s) in ({'format','producer','candidate','profile','ffmpeg','ffprobe','cpu','gpu','locks','limits','day'},{'format','producer','candidate','profile','ffmpeg','ffprobe','cpu','gpu','locks','limits','day','duration_profile'}),'spec schema')
    require(s['format']=='stage-major-spec/1','spec format')
    require(set(s['cpu'])=={'python'} and set(s['gpu'])=={'omni','demucs_whisper'} and all(set(v)=={'python','root'} for v in s['gpu'].values()),'spec runtimes')
    require(set(s['locks'])==set(LOCK_ROLES),'spec locks')
    require(set(s['limits'])=={n for n,_,_ in PHASES},'spec phases')
    for n,v in s['limits'].items():check_limits(v,'spec limits: '+n)
    require(s['day'] is None or re.fullmatch(r'\d{4}-\d{2}-\d{2}',s['day']),'spec day')
    require(all(P(v).is_absolute() for v in (s['producer'],s['candidate'],s['profile'],s['ffmpeg'],s['ffprobe'],s['cpu']['python'],*[x for g in s['gpu'].values() for x in g.values()],*s['locks'].values())),'absolute paths')
def coordinate_env(python,research):
    """Read the exact installed implementation inventory in its model venv."""
    try:q=subprocess.run([str(python),'-I','-B',str(P(research)/'demucs_resident.py'),'--coordinate-inventory'],check=True,capture_output=True,text=True,timeout=30)
    except subprocess.CalledProcessError as e:raise ValueError('coordinate runtime inventory failed') from e
    z=json.loads(q.stdout);require(z.get('format')=='demucs-coordinate-runtime/1','coordinate inventory')
    return z
def gpu_env(s,name,research):
    """Actual bytes of one qualified model environment; no model is loaded."""
    root=P(s['root']).resolve();python=P(s['python'])
    require(root.is_dir() and python.is_file(),'model environment paths: '+name)
    small=('omni-receipt.json','asset-cards/local.yaml') if name=='omni' else ('model-receipt.json','gpu_pipeline.py')
    files={n:sha(root/n) for n in small};receipt=read_json(root/small[0])
    models={}
    if name=='omni':
        require(receipt.get('model_card')=='omniASR_CTC_1B_v2' and receipt.get('device')=='cuda' and receipt.get('dtype')=='float16','Omni receipt')
        for item in receipt['files']:models['cache/'+item['path']]={'sha256':item['sha256']}
    else:
        models['models/955717e8-8726e21a.th']={'sha256':receipt['demucs_sha256']};models['models/large-v3.pt']={'sha256':receipt['whisper_sha256']}
    for rel,info in models.items():
        p=root/rel;require(p.is_file() and not p.is_symlink() and sha(p)==info['sha256'],'model bytes drift: '+rel);info['bytes']=p.stat().st_size
    names=sorted(receipt['packages'])
    try:out=subprocess.run([str(python),'-I','-B','-c',"import importlib.metadata as md,json,sys;print(json.dumps({'python':list(sys.version_info[:3]),'packages':{k:md.version(k) for k in "+json.dumps(names)+"}}))"],check=True,capture_output=True,text=True,timeout=180).stdout
    except subprocess.CalledProcessError as e:raise ValueError('package metadata query failed: '+name+' '+(e.stderr or '')[-200:]) from None
    actual=json.loads(out)
    require(all(actual['packages'][k]==v for k,v in receipt['packages'].items()),'package drift vs receipt: '+name)
    out={'root':str(root),'python':str(python),'python_sha256':sha(python),'python_version':'.'.join(map(str,actual['python'])),'packages':actual['packages'],'files':files,'models':models}
    if name=='demucs_whisper':
        # Execute only the metadata inventory entry in the exact model venv.
        out['coordinate_runtime']=coordinate_env(python,research)
    return out
def build(s,head,tree,worktree=None,generator=None):
    check_spec(s);os.umask(0o077)
    worktree=P(worktree or P(__file__).resolve().parents[3]).resolve();git_identity(worktree,head,tree)
    research=worktree/RESEARCH;require(P(generator or __file__).resolve().parent==research.resolve(),'generator must run from the exact worktree')
    scripts={n:bound_file(worktree,research,n) for n in SCRIPTS}
    producer=P(s['producer']).resolve();candidate=P(s['candidate']).resolve()
    sums=producer/'SHA256SUMS';producer_files={}
    for l in (x for x in sums.read_text(encoding='utf-8').splitlines() if x.strip()):
        h,_,name=l.partition('  ');p=producer/name
        require(ishash(h) and p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(producer) and sha(p)==h,'producer pin: '+name)
        producer_files[name]=h
    # The tree's own producer copy must be the same bytes as the qualified producer.
    require(bound_file(worktree,candidate,'SHA256SUMS')==sha(sums),'candidate producer manifest differs from qualified producer')
    for name,h in producer_files.items():require(bound_file(worktree,candidate,name)==h,'candidate producer copy: '+name)
    cpu_python=P(s['cpu']['python'])
    require(P(sys.executable).absolute()==cpu_python.absolute(),'run the generator under the qualified CPU interpreter')
    require(P(shutil.which('ffmpeg') or '').resolve()==P(s['ffmpeg']).resolve() and P(shutil.which('ffprobe') or '').resolve()==P(s['ffprobe']).resolve(),'decoder PATH')
    pins={'producer_sha256sums':sha(sums),'ffmpeg_sha256':sha(s['ffmpeg']),'ffprobe_sha256':sha(s['ffprobe'])}
    sys.path[:0]=[str(producer),str(candidate)]   # producer modules first; shared_pipeline exists only in the candidate
    from shared_pipeline.runtime import Runtime
    require(P(sys.modules['shared_pipeline.runtime'].__file__).resolve()==candidate/'shared_pipeline/runtime.py','candidate import path')
    import language_profile as lp
    require(P(lp.__file__).resolve()==producer/'language_profile.py','profile import path')
    profile=P(s['profile']).resolve()
    require(profile.is_relative_to(producer/'profiles') and producer_files.get(str(profile.relative_to(producer)))==sha(profile),'profile must be a pinned producer file')
    loaded=lp.load(profile);require(loaded['language']=='my' and set(loaded['asr_backends'])=={'omni','whisper'},'profile scope')
    rt=Runtime(producer,pins)
    from shared_pipeline.contracts import DURATION_PROFILES
    dp=s.get('duration_profile','standard-120');require(dp in DURATION_PROFILES,'duration profile');profile_bounds=DURATION_PROFILES[dp]
    cfg={'format':'stage-major-runtime/1','git':{'head':head,'tree':tree,'worktree':str(worktree.resolve())},'arms':list(ARMS),
         'duration':{'profile':dp,'max_seconds':profile_bounds['max_seconds'],'max_bytes':profile_bounds['max_bytes']},
         'producer':str(producer),'candidate':str(candidate),'profile':str(profile),'profile_sha256':sha(profile),
         'scripts':scripts,'producer_files':producer_files,'producer_sha256sums':sha(sums),
         'ffmpeg':str(P(s['ffmpeg']).resolve()),'ffprobe':str(P(s['ffprobe']).resolve()),'cpu_pins':pins,
         'cpu_runtime':rt.identity,'candidate_code':rt.manifest['candidate_code'],
         'cpu':{'python':str(cpu_python),'python_sha256':sha(cpu_python),'python_version':rt.manifest['python']['version'],'packages':{k:v['version'] for k,v in rt.manifest['packages'].items()}},
         'gpu':{n:gpu_env(s['gpu'][n],n,research) for n in ('omni','demucs_whisper')},
         'locks':{k:str(P(v)) for k,v in s['locks'].items()},'limits':s['limits'],'day':s['day'],'generated_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    require(all(P(v).is_file() for v in cfg['locks'].values()),'lock files must already exist')
    rt.verify()
    return cfg
def make_plan(cfg_path,cfg_sha,manifest_path):
    cfg=read_json(cfg_path);require(sha(cfg_path)==cfg_sha and cfg['format']=='stage-major-runtime/1','config pin')
    m=read_json(manifest_path);msha=sha(manifest_path)
    require(m.get('format')=='stage-major-synthetic-fixtures/1' and m.get('synthetic_only') is True and [r['id'] for r in m['files']]==['synthetic-a','synthetic-b'],'fixture manifest')
    require(len({r['sha256'] for r in m['files']})==2 and all(ishash(r['sha256']) for r in m['files']),'distinct source pins')
    require(all(.5<=r['seconds']<=cfg['duration']['max_seconds'] and r['bytes']<=cfg['duration']['max_bytes'] for r in m['files']),'fixtures inside the duration profile')
    return {'format':'stage-major-synthetic/2','profile_sha256':cfg['profile_sha256'],'source_manifest_sha256':msha,'phase_runtime':{n:digest({'config':cfg_sha,'phase':n}) for n,_,_ in PHASES},'tracks':[{'id':r['id'],'sha256':r['sha256']} for r in m['files']],'duration':cfg['duration']}
def make_admitted_plan(cfg_path,cfg_sha,manifest_path,admission_path,admission_sha):
    """A plan over privately admitted real contents. The admission receipt is
    checked against this exact code and config, then against the source root
    through the manifest's parent directory. The plan names content hashes, so
    it is private like the receipt and the root; building it is not an
    execution admission either."""
    import stage_major_admitted
    cfg=read_json(cfg_path);require(sha(cfg_path)==cfg_sha and cfg['format']=='stage-major-runtime/1','config pin')
    a=read_json(admission_path);require(sha(admission_path)==admission_sha,'admission receipt pin')
    stage_major_admitted.check_receipt(a,cfg_sha,cfg['git']['head'],cfg['git']['tree'])
    stage_major_admitted.verify(P(manifest_path).parent,a);msha=sha(manifest_path)
    return {'format':'stage-major-admitted/1','profile_sha256':cfg['profile_sha256'],'source_manifest_sha256':msha,'phase_runtime':{n:digest({'config':cfg_sha,'phase':n}) for n,_,_ in PHASES},
            'tracks':[{'id':r['id'],'sha256':r['sha256']} for r in read_json(manifest_path)['files']],'duration':cfg['duration'],'admission':{'issue':a['issue'],'comment_id':a['comment_id'],'receipt_sha256':admission_sha}}
def main():
    os.umask(0o077);p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
    b=sub.add_parser('build');b.add_argument('--spec',type=P,required=True);b.add_argument('--expect-head',required=True);b.add_argument('--expect-tree',required=True);b.add_argument('--out',type=P,required=True)
    q=sub.add_parser('plan');q.add_argument('--config',type=P,required=True);q.add_argument('--config-sha',required=True);q.add_argument('--manifest',type=P,required=True);q.add_argument('--out',type=P,required=True)
    q.add_argument('--admission',type=P);q.add_argument('--admission-sha')   # an admitted plan: both required
    x=p.parse_args()
    if x.action=='build':
        cfg=build(read_json(x.spec),x.expect_head,x.expect_tree);write(x.out,cfg)
        print(canonical({'status':'CONFIG_WRITTEN','config_sha256':sha(x.out),'cpu_runtime':cfg['cpu_runtime'],'candidate_code':cfg['candidate_code'],'git':cfg['git']}))
    else:
        require(bool(x.admission)==bool(x.admission_sha),'an admitted plan needs --admission and --admission-sha together')
        plan=make_admitted_plan(x.config,x.config_sha,x.manifest,x.admission,x.admission_sha) if x.admission else make_plan(x.config,x.config_sha,x.manifest);write(x.out,plan)
        # An admitted plan names private contents: its transcript stays on the authorized host.
        print(canonical({'status':'PLAN_WRITTEN','plan_sha256':sha(x.out),'plan':digest(plan),'phase_runtime':plan['phase_runtime'],'tracks':plan['tracks']}))
if __name__=='__main__':main()
