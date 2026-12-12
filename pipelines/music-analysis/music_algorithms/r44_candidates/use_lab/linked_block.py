"""Source-free block lab: linked stereo dynamics and optional exact-law JIT.
No external audio reader/dispatcher; bounded full-array transactional rendering.
"""
import argparse,json,platform
from dataclasses import asdict
from functools import lru_cache
import numpy as np
from scipy import signal,fft
import block_chain as c
import workflows as w
HERE=c.HERE
BASE='219f589bfd543115ee0b743e015e4e59599d97ee'

def envelope(power,a,b,state):
    out=np.empty(len(power),dtype=np.float64);v=state
    for i,u in enumerate(power):
        k=a if u>v else b
        v=k*v+(1-k)*u;out[i]=v
    return out,v

@lru_cache(maxsize=1)
def compiled():
    # Explicit optional backend; no auto-install or silent fallback.
    import numba
    return numba.njit(cache=False,fastmath=False)(envelope)

def compress(q,s,state,backend):
    p=q.astype(float)**2
    if q.ndim==2:p=np.maximum(p[:,0],p[:,1])
    a=np.exp(-1/(c.RATE*s.attack_ms/1000));b=np.exp(-1/(c.RATE*s.release_ms/1000))
    fn=envelope if backend=='scalar' else compiled()
    env,v=fn(p,a,b,state)
    gain=10**(-np.maximum(10*np.log10(np.maximum(env,1e-12))-s.threshold_db,0)*(1-1/s.ratio)/20)
    return c.quant(q*(gain[:,None] if q.ndim==2 else gain)),v,gain

def run(x,h,s=c.Settings(),block=8192,*,backend='scalar',reset=False):
    if backend not in ('scalar','jit') or type(reset)!=bool:raise ValueError('backend/flags')
    if type(x)!=np.ndarray or x.dtype!=np.float32 or x.ndim not in (1,2) or (x.ndim==2 and x.shape[1]!=2):raise ValueError('mono/stereo geometry')
    c.check(x if x.ndim==1 else x[:,0],h,s,block)
    if not np.isfinite(x).all() or np.max(abs(x))>1:raise ValueError('all-channel range')
    before=w.fp(x);ir=w.fp(h);mono=x.ndim==1
    z=x[:,None] if mono else x;nch=z.shape[1];h64=h.astype(float)
    sos=signal.butter(s.order,s.hz,fs=c.RATE,btype='highpass',output='sos')
    zi=np.zeros((len(sos),2,nch));hist=np.zeros((len(h)-1,nch));v=0.
    nfft=fft.next_fast_len(block+len(h)-1,real=True);H=fft.rfft(h64,nfft)[:,None]
    out=np.empty_like(z);completed=0;min_gain=1.
    for start in range(0,len(z),block):
        stop=min(start+block,len(z))
        if reset:zi.fill(0);hist.fill(0);v=0.
        try:
            q,zi=signal.sosfilt(sos,z[start:stop].astype(float),axis=0,zi=zi);q=c.quant(q)
            d,v,g=compress(q[:,0] if mono else q,s,v,backend);min_gain=min(min_gain,float(g.min()))
            if mono:d=d[:,None]
            ext=np.concatenate((hist,d.astype(float)),axis=0);hist=ext[-(len(h)-1):].copy()
            wet=fft.irfft(fft.rfft(ext,nfft,axis=0)*H,nfft,axis=0)[len(h)-1:len(h)-1+len(d)]
            out[start:stop]=c.quant((1-s.wet)*d.astype(float)+s.wet*wet)
        except ArithmeticError:
            return x.copy(),dict(status='ABSTAIN',reason='STAGE_OUTPUT_RANGE',completed_blocks=completed,input=before,output=before,selected=False,backend=backend,reset=reset,scope='GENERATED_FIXTURES_ONLY',execution_authority=False)
        completed+=1
    if before!=w.fp(x) or ir!=w.fp(h):raise ValueError('input mutation')
    y=out[:,0] if mono else out
    return y,dict(status='RENDERED',selected=not reset,backend=backend,reset=reset,completed_blocks=completed,input=before,output=w.fp(y),ir=ir,settings=asdict(s),block=block,min_gain=min_gain,detector='SQUARED_MONO_OR_MAX_CHANNEL_POWER',tail='CROPPED',scope='GENERATED_FIXTURES_ONLY',execution_authority=False)

def reference(x,h,s):
    # Independent one-shot stereo control, using scalar recurrence and per-channel convolution.
    q=c.quant(signal.sosfilt(signal.butter(s.order,s.hz,fs=c.RATE,btype='highpass',output='sos'),x.astype(float),axis=0))
    d,_,_=compress(q,s,0.,'scalar')
    wet=np.column_stack([signal.oaconvolve(d[:,i].astype(float),h.astype(float))[:len(x)] for i in range(2)])
    return c.quant((1-s.wet)*d.astype(float)+s.wet*wet)

def fixture(i):
    x,h,s=c.fixture(i)
    if i==0:return x,h,s
    t=np.arange(len(x))/c.RATE
    if i==3:return np.column_stack((.2*x,x)).astype('f4'),h,s
    right=(.07*np.sin(2*np.pi*730*t)+.19*(1+np.sin(2*np.pi*.51*t))/2*np.sin(2*np.pi*1450*t)).astype('f4')
    return np.column_stack((x,right)).astype('f4'),h,s

def evaluate():
    import numba,llvmlite
    rows=[]
    for i in range(4):
        x,h,s=fixture(i);block=[12000,4096,8192,12000][i]
        y,r=run(x,h,s,block,backend='jit');old,orr=run(x,h,s,block)
        assert np.array_equal(y,old)
        if i==3:
            rows.append(dict(case=i,receipt=r,scalar=orr,exact_rollback=bool(np.array_equal(y,x))));continue
        ref=c.run(x,h,s,block)[0] if i==0 else reference(x,h,s)
        reset,rr=run(x,h,s,block,backend='jit',reset=True)
        alt,ar=run(x,h,s,block+307,backend='jit')
        q=c.quant(signal.sosfilt(signal.butter(s.order,s.hz,fs=c.RATE,btype='highpass',output='sos'),x.astype(float),axis=0))
        d,_,g=compress(q,s,0.,'scalar')
        row=dict(case=i,frames=len(x),channels=1 if x.ndim==1 else 2,receipt=r,scalar=orr,reference=w.fp(ref),rmse=c.rmse(y,ref),reset_rmse=c.rmse(reset,ref),reset_receipt=rr,alternate_rmse=c.rmse(y,alt),alternate_receipt=ar,exact_jit_scalar=True,grid16_peak=w.grid(y))
        if x.ndim==2:
            # Independent unlinked control of dynamics only; compare channel balance change.
            unlinked=np.column_stack([compress(q[:,j],s,0.,'scalar')[0] for j in range(2)])
            # Cross-product error vanishes when gain is shared, without dividing near zeros.
            def imbalance(a):return c.rmse(a[:,0].astype(float)*q[:,1],a[:,1].astype(float)*q[:,0])
            row.update(linked_balance_error=imbalance(d),unlinked_balance_error=imbalance(unlinked),min_gain=float(g.min()),unlinked_right_rms=w.rms(unlinked[:,1]),linked_right_rms=w.rms(d[:,1]))
        rows.append(row)
    return dict(format='audio-kg-r44-linked-block/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',execution_authority=False,quality='NOT_ASSESSED',runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=w.scipy.__version__,numba=numba.__version__,llvmlite=llvmlite.__version__),source_sha256=w.sha((HERE/'linked_block.py').read_bytes()),prior_source_sha256=w.sha((HERE/'block_chain.py').read_bytes()),bindings=c.pins(),cases=rows)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);a=p.parse_args();r=evaluate()
    if a.action=='verify':
        assert r==json.loads((HERE/'LINKED-RESULTS.json').read_text());print('PASS exact four-case replay')
    else:print(json.dumps(r,indent=2,allow_nan=False))
