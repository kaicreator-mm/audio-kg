"""Synthetic equivalence benchmark against pinned existing CPU feature functions.
No change to producer or persisted pipeline stages.
"""
import array,hashlib,json,math,os,pathlib,statistics,subprocess,sys,tempfile,time,wave
from pcm_cache_contract import Cache
import acoustic,features
import numpy as np
P=pathlib.Path
MANIFEST='9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa'
FFMPEG='bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6'
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def feature_run(src,reuse,decoder):
    # Per-track, synchronous research adapter. Only the exact mono recipe of
    # the pinned producer is reused. No cache across stems or files.
    before=sha(src);orig=acoustic.decode;other=features.decode
    cache=Cache(64*1024**2);calls=0;decodes=0;decode_ns=0
    recipe={'stream':0,'sample_rate':22050,'channels':1,'format':'f32le'}
    def decode(path):
        nonlocal calls,decodes,decode_ns
        if P(path)!=src:raise ValueError('unexpected source')
        calls+=1
        def produce():
            nonlocal decodes,decode_ns
            t=time.perf_counter_ns();y=orig(path);decode_ns+=time.perf_counter_ns()-t;decodes+=1
            return y.astype('<f4',copy=False).tobytes()
        if not reuse:
            t=time.perf_counter_ns();y=orig(path);decode_ns+=time.perf_counter_ns()-t;decodes+=1;return y
        b,hit=cache.get(before,decoder,recipe,produce)
        # Match the original writable array semantics; no shared mutable view.
        return np.frombuffer(b,dtype='<f4').copy()
    acoustic.decode=features.decode=decode
    t=time.perf_counter_ns()
    try:result={'basic':features.basic(src),'harmony':features.harmonic_structure(src),'production':features.production(src)}
    finally:acoustic.decode=orig;features.decode=other
    wall=time.perf_counter_ns()-t
    if sha(src)!=before or calls!=4 or decodes!=(1 if reuse else 4):raise ValueError('source or expected call count drift')
    return {'output_sha256':hashlib.sha256(canonical(result)).hexdigest(),'calls':calls,'mono_decodes':decodes,'decode_ns':decode_ns,'wall_ns':wall}
def main():
    import shutil
    s=P(acoustic.__file__).parent
    if sha(s/'SHA256SUMS')!=MANIFEST or sha(P(shutil.which('ffmpeg')).resolve())!=FFMPEG:raise ValueError('runtime pin')
    subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=s,check=True,stdout=subprocess.DEVNULL)
    with tempfile.TemporaryDirectory() as td:
        d=P(td);p=d/'fixture.wav';mp=d/'fixture.mp3'
        sr=44100;t=np.arange(sr*12)/sr
        signal=.12*np.sin(2*np.pi*220*t)+.06*np.sin(2*np.pi*277.18*t)+.04*np.sin(2*np.pi*329.63*t)
        signal*=.7+.3*np.sin(2*np.pi*2*t)
        a=np.column_stack([signal,signal*.75+.025*np.sin(2*np.pi*440*t)])
        with wave.open(str(p),'wb') as w:w.setparams((2,2,sr,len(t),'NONE',''));w.writeframes((a*32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(p),'-c:a','libmp3lame','-b:a','192k',str(mp)],check=True,timeout=30)
        cases=[]
        for src in (p,mp):
            runs={'baseline':[],'reuse':[]}
            # Warm both paths before alternating measured rounds.
            a,b=feature_run(src,False,FFMPEG),feature_run(src,True,FFMPEG)
            if a['output_sha256']!=b['output_sha256']:raise ValueError('feature output drift')
            for i in range(3):
                for reuse in ((False,True) if i%2==0 else (True,False)):
                    q=feature_run(src,reuse,FFMPEG)
                    if q['output_sha256']!=a['output_sha256']:raise ValueError('feature output drift')
                    runs['reuse' if reuse else 'baseline'].append(q)
            cases.append({'format':src.suffix,'input_sha256':sha(src),'output_sha256':a['output_sha256'],'runs':runs,'median_wall_ns':{k:int(statistics.median(v['wall_ns'] for v in x)) for k,x in runs.items()},'median_decode_ns':{k:int(statistics.median(v['decode_ns'] for v in x)) for k,x in runs.items()}})
    print(json.dumps({'status':'SYNTHETIC_EXISTING_CPU_FEATURE_EQUIVALENCE_ONLY','cases':cases,'acceptedClaims':0,'producer_changed':False},sort_keys=True))
if __name__=='__main__':main()
