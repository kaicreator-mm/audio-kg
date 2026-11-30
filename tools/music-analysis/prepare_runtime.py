"""Isolated, resumable setup candidate (#180). Does not run GPU inference.
Existing pilot roots are read-only verification targets, never setup targets.
"""
import argparse,fcntl,hashlib,json,os,pathlib,re,shutil,subprocess,sys,tempfile
P=pathlib.Path
WHISPER='e5b1a55b89c1367dacf97e3e19bfd829a01529dbfdeefa8caeb59b3f1b81dadb'
DEM='955717e8-8726e21a.th'
OMNI='omniASR-CTC-1B-v2.pt'
TOKEN='omniASR_tokenizer_written_v2.model'
REV='81f51e224ce9e74b02cc2a3eaf21b2d91d743455'
PINS={'whisper':{'torch':'2.7.1+cu118','torchaudio':'2.7.1+cu118','demucs':'4.0.1','soundfile':'0.13.1'},'omni':{'torch':'2.8.0+cu126','torchaudio':'2.8.0+cu126','fairseq2':'0.5.2','fairseq2n':'0.5.2+cu126','soundfile':'0.13.1'}}
MIRROR='https://pypi.org/simple'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def pin(x):return isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) is not None
def acquire(dest,url,expected,download=None):
    if not pin(expected) or not url.startswith('https://'):raise ValueError('full hash and HTTPS required')
    part=dest.with_name(dest.name+'.part')
    if dest.is_symlink() or part.is_symlink():raise ValueError('symlinked asset')
    if dest.exists():
        if not dest.is_file() or sha(dest)!=expected:raise ValueError('existing asset hash mismatch')
        return 'VERIFIED_EXISTING'
    if part.is_file() and sha(part)==expected:
        part.rename(dest);return 'PROMOTED_COMPLETE_PARTIAL'
    if download is None:
        def download(p,u):
            subprocess.run(['curl','--fail','--location','--proto','=https','--retry','3','--connect-timeout','20','--max-time','1800','--continue-at','-','--output',str(p),u],check=True,timeout=1830)
    download(part,url)
    if not part.is_file() or sha(part)!=expected:raise ValueError('download hash mismatch; partial retained')
    part.rename(dest)
    return 'VERIFIED_DOWNLOADED'
def package_check(pins,actual):
    if any(actual.get(k)!=v for k,v in pins.items()):raise ValueError('package variant drift')
def marker(root,kind,prepare):
    m=root/'setup-owner.json';expected={'format':'audio-kg-isolated-setup/1','kind':kind}
    if not prepare:return
    if m.exists():
        if json.loads(m.read_text())!=expected:raise ValueError('setup root ownership mismatch')
    else:
        if any(root.iterdir()):raise ValueError('existing non-owned root; verify-only')
        with m.open('x') as f:json.dump(expected,f,sort_keys=True)
def write_new(p,x):
    if p.exists():
        if json.loads(p.read_text())!=x:raise ValueError('receipt drift; create fresh root')
        return
    with p.open('x') as f:json.dump(x,f,sort_keys=True)
def pip(py,*args,env):
    subprocess.run([str(py),'-m','pip',*args],check=True,timeout=3000,env=env)
def packages(py,names,env):
    code="import json,sys,importlib.metadata as m;print(json.dumps({x:m.version(x) for x in sys.argv[1:]}))"
    return json.loads(subprocess.check_output([str(py),'-I','-c',code,*names],text=True,timeout=30,env=env))
def verify(root,kind,env,expected=None):
    py=root/'venv/bin/python'
    subprocess.run([str(py),'-m','pip','check'],check=True,timeout=90,env=env)
    names=list(dict.fromkeys([*PINS[kind],'pip','numpy','cffi']+(['openai-whisper'] if kind=='whisper' else ['omnilingual_asr'])))
    actual=packages(py,names,env);package_check(PINS[kind],actual)
    # Read actual compatible worker receipts; do not alter existing plan identity.
    if kind=='whisper':
        receipt=json.loads((root/'model-receipt.json').read_text())
        if not pin(receipt['demucs_sha256']) or not receipt['demucs_sha256'].startswith('8726e21a') or receipt['whisper_sha256']!=WHISPER:raise ValueError('model identity')
        if expected and receipt['demucs_sha256']!=expected:raise ValueError('Demucs full hash mismatch')
        for name,h in ((DEM,receipt['demucs_sha256']),('large-v3.pt',WHISPER)):
            if sha(root/'models'/name)!=h:raise ValueError('asset drift')
        package_check(receipt['packages'],actual)
        code="""import torch,torchaudio,tempfile,pathlib
assert 'soundfile' in torchaudio.list_audio_backends()
with tempfile.TemporaryDirectory() as d:
 p=pathlib.Path(d)/'test.wav';torchaudio.save(str(p),torch.zeros((2,1600)),16000)
 x,s=torchaudio.load(str(p));assert s==16000 and x.shape==(2,1600)
print('CPU_AUDIO_IO_PASS')"""
    else:
        receipt=json.loads((root/'omni-receipt.json').read_text())
        if receipt['model_card']!='omniASR_CTC_1B_v2' or receipt['upstream_commit']!=REV or receipt['device']!='cuda' or receipt['dtype']!='float16':raise ValueError('Omni receipt drift')
        files={i['path']:i['sha256'] for i in receipt['files']}
        if len(receipt['files'])!=2 or set(files)!={OMNI,TOKEN} or any(not pin(h) or sha(root/'cache'/n)!=h for n,h in files.items()):raise ValueError('asset drift')
        package_check(receipt['packages'],actual)
        code="import torch,torchaudio,fairseq2,soundfile; from omnilingual_asr.models.inference.pipeline import ASRInferencePipeline; print('CPU_IMPORT_PASS')"
    subprocess.run([str(py),'-I','-c',code],check=True,timeout=90,env=env)
    return {'format':'audio-kg-setup-verification/1','kind':kind,'packages':actual,'status':'SETUP_VERIFIED_NOT_GPU_VALIDATED'}
def prepare(x,root,env):
    py=root/'venv/bin/python';variant='cu118' if x.kind=='whisper' else 'cu126'
    if shutil.disk_usage(root).free<30*1024**3:raise RuntimeError('setup disk guard')
    for n in ('work','pip-cache','models' if x.kind=='whisper' else 'cache'): (root/n).mkdir(exist_ok=True)
    env.update(TMPDIR=str(root/'work'),PIP_CACHE_DIR=str(root/'pip-cache'),PIP_DEFAULT_TIMEOUT='120',PIP_RETRIES='3',PIP_RESUME_RETRIES='10')
    subprocess.run([x.python,'-I','-c','import sys; assert sys.version_info[:2]==(3,10)'],check=True,timeout=20,env=env)
    if not py.is_file():subprocess.run([x.python,'-m','venv',str(root/'venv')],check=True,timeout=120,env=env)
    pip(py,'install','--disable-pip-version-check','--index-url',MIRROR,'pip==26.3',env=env)
    constraints=root/'constraints.txt';text='\n'.join(k+'=='+v for k,v in PINS[x.kind].items())+'\n'
    if constraints.exists() and constraints.read_text()!=text:raise ValueError('constraints drift')
    constraints.write_text(text);env['PIP_CONSTRAINT']=str(constraints)
    pip(py,'install','--disable-pip-version-check','--index-url','https://download.pytorch.org/whl/'+variant,'--extra-index-url',MIRROR,*[k+'=='+PINS[x.kind][k] for k in ('torch','torchaudio')],env=env)
    if x.kind=='whisper':
        pip(py,'install','--disable-pip-version-check','--index-url',MIRROR,'demucs==4.0.1','openai-whisper==20250625','soundfile==0.13.1',env=env)
        p=root/'models'
        acquire(p/DEM,'https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/'+DEM,x.demucs_sha)
        acquire(p/'large-v3.pt','https://openaipublic.azureedge.net/main/whisper/models/'+WHISPER+'/large-v3.pt',WHISPER)
        names=['torch','torchaudio','demucs','openai-whisper','numpy']
        write_new(root/'model-receipt.json',{'demucs_sha256':x.demucs_sha,'whisper_sha256':WHISPER,'demucs_upstream_sha_prefix':'8726e21a','whisper_model':'large-v3','packages':packages(py,names,env)})
    else:
        # Explicit downloaded variant; no generic fairseq index fallback.
        w=root/'wheels';w.mkdir(exist_ok=True)
        base='https://fair.pkg.atmeta.com/fairseq2/whl/pt2.8.0/cu126/'
        n='fairseq2n-0.5.2+cu126-cp310-cp310-manylinux_2_28_x86_64.whl';f='fairseq2-0.5.2-py3-none-any.whl'
        acquire(w/n,base+'fairseq2n/'+n.replace('+','%2B'),x.fairseq2n_sha)
        acquire(w/f,base+'fairseq2/'+f,x.fairseq2_sha)
        pip(py,'install','--disable-pip-version-check','--index-url',MIRROR,str(w/n),str(w/f)+'[arrow]','omnilingual-asr @ git+https://github.com/facebookresearch/omnilingual-asr.git@'+REV,'soundfile==0.13.1',env=env)
        p=root/'cache'
        acquire(p/OMNI,'https://dl.fbaipublicfiles.com/mms/'+OMNI,x.model_sha)
        acquire(p/TOKEN,'https://dl.fbaipublicfiles.com/mms/'+TOKEN,x.token_sha)
        names=['torch','torchaudio','fairseq2','fairseq2n','omnilingual_asr','soundfile','numpy']
        write_new(root/'omni-receipt.json',{'model_card':'omniASR_CTC_1B_v2','device':'cuda','dtype':'float16','upstream_commit':REV,'packages':packages(py,names,env),'files':[{'path':OMNI,'sha256':x.model_sha},{'path':TOKEN,'sha256':x.token_sha}]})
    if shutil.disk_usage(root).free<12*1024**3:raise RuntimeError('post-setup disk guard')
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--kind',choices=PINS,required=True);a.add_argument('--prepare',action='store_true');a.add_argument('--python');a.add_argument('--demucs-sha');a.add_argument('--fairseq2-sha');a.add_argument('--fairseq2n-sha');a.add_argument('--model-sha');a.add_argument('--token-sha');x=a.parse_args()
    if not x.root.is_absolute() or x.root.is_symlink():a.error('absolute non-symlink root required')
    root=x.root.resolve();env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    for key in list(env):
        if key.startswith('PIP_'):env.pop(key)
    if not x.prepare:
        print(json.dumps(verify(root,x.kind,env,x.demucs_sha),sort_keys=True));return
    if not x.python or not P(x.python).is_absolute():a.error('absolute Python 3.10 path required')
    if x.kind=='whisper' and (not pin(x.demucs_sha) or not x.demucs_sha.startswith('8726e21a')):a.error('independently qualified Demucs full hash required')
    if x.kind=='omni' and not all(pin(v) for v in (x.fairseq2_sha,x.fairseq2n_sha,x.model_sha,x.token_sha)):a.error('full asset hashes required')
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    marker(root,x.kind,True)
    with (root/'setup.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        prepare(x,root,env)
        result=verify(root,x.kind,env,x.demucs_sha)
        write_new(root/'deployment-receipt.json',result);print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
