"""Research-only native multi-track Demucs 4.0.1 adapter.
No dispatch CLI. Actual model execution needs an exact independently
admitted synthetic plan. Reuses upstream native multi-track loop.
"""
import hashlib,json,pathlib,re,wave,importlib.metadata as md
P=pathlib.Path
STEMS=('bass','drums','other','vocals')
MODEL='955717e8'
MODEL_SHA='8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4'
MAX_TRACKS=11   # the sealed synthetic pair, or admitted-01..admitted-11
TRACK_NAME=re.compile(r'synthetic-[ab]|admitted-(0[1-9]|1[01])')   # an input's stem becomes its native output directory name
PACKAGE_PINS={'separate.py':'3ca74c33421850682ceac3582305f4d46e2c296de96f8db69ddb2cf0568d9f79','audio.py':'838b072696ba982b4cadbad5e6a00d5a03ef6763692eed136e0384c8cc5df8a8','pretrained.py':'78ea0373c18adb834b6d2616bf84ab7cedffd42cfb9b01ef5ef006d59e0cce19','apply.py':'316278eeb028c66f99befa4201edca7f598166628aeec8e40a08544f00aa21df'}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    with P(p).open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
        return h.hexdigest()
def wav_info(p,max_seconds=120):
    # Whole file is separated by the native per-segment loop; only the input cap scales.
    # The cap is the frame count read from the header, not a byte count: a transcoded
    # WAV carries a longer header than the bare 44 bytes, and a byte bound derived from
    # the duration refused a track of exactly the cap (2026-12-02).
    p=P(p);require(p.is_file() and not p.is_symlink() and 44<=p.stat().st_size,'WAV file bound')
    with wave.open(str(p),'rb') as w:
        n=w.getnframes()
        require(w.getnchannels()==2 and w.getsampwidth()==2 and w.getframerate()==44100 and w.getcomptype()=='NONE' and 22050<=n<=max_seconds*44100,'WAV PCM format')
        data=w.readframes(n);require(len(data)==n*4,'WAV truncated')
    return n
def validate_tracks(tracks,max_seconds=120):
    require(isinstance(tracks,list) and 1<=len(tracks)<=MAX_TRACKS,'bounded batch')
    names=set();pins=set();out=[]
    for t in tracks:
        require(isinstance(t,dict) and set(t)=={'path','sha256'},'track schema')
        p=P(t['path']);require(p.is_absolute() and p.suffix=='.wav' and TRACK_NAME.fullmatch(p.stem),'track naming')
        require(p.stem not in names and t['sha256'] not in pins,'distinct tracks')
        n=wav_info(p,max_seconds);require(sha(p)==t['sha256'],'input pin')
        names.add(p.stem);pins.add(t['sha256']);out.append((p,n,t['sha256']))
    return out
def argv(root,out,tracks):
    return ['--repo',str(P(root)/'models'),'-n',MODEL,'-d','cuda','--segment','5','--shifts','0','-j','0','-o',str(out),*[str(p) for p,_,_ in tracks]]
def run_native(root,out,tracks,verify,invoke,max_seconds=120):
    """Verified inputs, unchanged original CLI args with multiple paths.
    Injectable callbacks for offline tests. No implicit GPU execution.
    """
    out=P(out);require(not out.exists() and out.parent.is_dir() and out.parent.stat().st_mode&0o077==0,'fresh private output')
    bound=validate_tracks(tracks,max_seconds);verify()
    invoke(argv(root,out,bound))
    verify()
    rows=[]
    model_out=out/MODEL
    require(model_out.is_dir() and not model_out.is_symlink() and {p.name for p in model_out.iterdir()}=={p.stem for p,_,_ in bound},'track output set')
    for p,n,h in bound:
        require(sha(p)==h,'input drift')
        d=model_out/p.stem
        require(d.is_dir() and not d.is_symlink() and {q.name for q in d.iterdir()}=={s+'.wav' for s in STEMS},'four stem set')
        result={}
        for stem in STEMS:
            q=d/(stem+'.wav');require(wav_info(q,max_seconds)==n,'stem frame count')
            result[stem]={'sha256':sha(q),'frames':n}
        rows.append({'input_sha256':h,'stems':result})
    return {'status':'UNVERIFIED_SEPARATION_CANDIDATE','tracks':rows,'acceptedClaims':0}
def qualified_callbacks(root,expected_receipt,expected_worker,producer_dir):
    """Prepare actual callbacks only after external exact execution admission.
    No implicit downloads, no alternate checkpoint or CPU fallback.
    """
    import os,sys
    root=P(root).resolve();producer=P(producer_dir).resolve()
    require(sha(producer/'workers.py')==expected_worker,'worker pin')
    sys.path.insert(0,str(producer));sys.path.insert(0,str(root))
    import workers,gpu_pipeline
    require(P(workers.__file__).resolve()==producer/'workers.py' and P(gpu_pipeline.__file__).resolve()==root/'gpu_pipeline.py','import path')
    def verify():
        require(sha(root/'model-receipt.json')==expected_receipt,'receipt pin')
        r=gpu_pipeline.verify_models(root)
        require(r['demucs_sha256']==MODEL_SHA and md.version('demucs')=='4.0.1','model identity')
        dist=md.distribution('demucs')
        for n,h in PACKAGE_PINS.items():require(sha(dist.locate_file('demucs/'+n))==h,'Demucs package drift')
        require(sha(producer/'workers.py')==expected_worker,'worker drift')
    def invoke(args):
        verify();workers.check_gpu()
        os.environ['TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD']='1'
        import demucs.separate
        require(sha(P(demucs.separate.__file__))==PACKAGE_PINS['separate.py'],'loaded module pin')
        demucs.separate.main(args)
    return verify,invoke
