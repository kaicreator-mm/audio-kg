"""Is the Producer's harmony_structure vector reproducible across process
environments? (Diagnosis of the harness's first run, 2026-12-02: the only
content difference between the original engine's fresh ledger and the served
ledger was two elements of this vector at 1e-7.) Computes the vector of one
synthetic fixture once and prints: environment facts, the sha256 of the JSON
vector, and the two elements that differed. Synthetic input only; no GPU.
  usage: python akg-hs-repro.py <producer dir> <wav>
"""
import hashlib,json,os,pathlib,sys,threading
P=pathlib.Path
producer,wav=sys.argv[1],P(sys.argv[2]);sys.path.insert(0,producer)
import numpy as np
info={'cpu_count':os.cpu_count(),'numpy':np.__version__}
try:
    import threadpoolctl,json as j
    pools=threadpoolctl.threadpool_info();info['blas']=[(p.get('internal_api'),p.get('num_threads'),p.get('version')) for p in pools]
except Exception as e:info['threadpoolctl']='unavailable: '+type(e).__name__
try:
    import numba;info['numba']=numba.__version__;info['numba_threads']=numba.config.NUMBA_NUM_THREADS
except Exception as e:info['numba']='unavailable: '+type(e).__name__
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMBA_CACHE_DIR'):info[k]=os.environ.get(k)
import features
t=threading.active_count()
v=features.harmonic_structure(wav)['vector']
raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode()
print(json.dumps({'env':info,'threads_in_process':t,'vector_len':len(v),'vector_sha256':hashlib.sha256(raw).hexdigest(),'v12':v[12],'v25':v[25]},sort_keys=True,default=str))
