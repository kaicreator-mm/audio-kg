"""Bounded generated-fixture integration of causal EQ, dynamics and IR.
Not a real audio dispatcher. Full output staged in memory; zero initial state,
continuous float64 internal state, float32 between processors, cropped IR tail.
"""
import argparse,json,platform
from dataclasses import dataclass,asdict
import numpy as np
from scipy import signal,fft
from time import perf_counter
import workflows as w

HERE=w.ROOT/'use_lab'
BASE='b620541b7c142cadcc1716460ce2a4f9a22b7ba3'
RATE=48000
IDS=('p04.butter_pass','p04.sample_envelope_compress','p04.convolution_room')
@dataclass(frozen=True)
class Settings:
    hz:float=300.
    order:int=4
    threshold_db:float=-20.
    ratio:float=4.
    attack_ms:float=5.
    release_ms:float=80.
    wet:float=.3

def check(x,h,s,block):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=RATE*30 or not np.isfinite(x).all() or np.max(abs(x))>1:raise ValueError('finite mono float32 48k 0.25–30s')
    if type(block)!=int or not 1024<=block<=48000:raise ValueError('block bounds')
    if not isinstance(h,np.ndarray) or h.ndim!=1 or h.dtype.kind not in 'fiu' or not 2<=len(h)<=48000 or not np.isfinite(h).all() or np.sum(abs(h.astype(float)))>4:raise ValueError('IR bounds')
    if type(s)!=Settings:raise ValueError('settings')
    for v,lo,hi in [(s.hz,40,12000),(s.threshold_db,-40,-6),(s.ratio,1,8),(s.attack_ms,1,50),(s.release_ms,10,300),(s.wet,0,1)]:w.mature._num(v,lo,hi)
    w.mature._int(s.order,2,6)

def pins():
    rows=w.load_related()
    for ident,fn in zip(IDS,(w.mature.butter_pass,w.mature.sample_envelope_compress,w.production.convolution_room)):
        row=rows[ident]
        # catalog association source path may include the root; use actual module file.
        import inspect
        actual=__import__('pathlib').Path(inspect.getfile(fn)).resolve()
        assert actual.is_relative_to(w.ROOT)
        # source is the association's source record (schema checked by load_related).
        assert w.sha(actual.read_bytes())==row['source']['sha256'],ident
    return {i:{'source':rows[i]['source'],'catalog_entry_sha256':rows[i]['catalog_entry_sha256']} for i in IDS}

def quant(y):
    if not np.isfinite(y).all() or np.max(abs(y))>1:raise ArithmeticError('STAGE_OUTPUT_RANGE')
    return y.astype('f4')

def continuous_compress(x,s,state):
    a=np.exp(-1/(RATE*s.attack_ms/1000));b=np.exp(-1/(RATE*s.release_ms/1000))
    p=x.astype(float)**2;env=np.empty(len(x));v=state
    for i,u in enumerate(p):
        k=a if u>v else b;v=k*v+(1-k)*u;env[i]=v
    g=10**(-np.maximum(10*np.log10(np.maximum(env,1e-12))-s.threshold_db,0)*(1-1/s.ratio)/20)
    return quant(x*g),v

def run(x,h,s=Settings(),block=8192,*,reset=False,cache=True):
    """State is local to one invocation. No partial output is selected on refusal.
    reset=True is an intentionally wrong diagnostic control; cache=False same law.
    """
    check(x,h,s,block)
    if type(reset)!=bool or type(cache)!=bool:raise ValueError('flags')
    original_h=h;ir=w.fp(h);h=h.astype(float);before=w.fp(x);sos=signal.butter(s.order,s.hz,fs=RATE,btype='highpass',output='sos');zi=np.zeros((len(sos),2));v=0.;hist=np.zeros(len(h)-1)
    nfft=fft.next_fast_len(block+len(h)-1,real=True)
    H=fft.rfft(h,nfft) if cache else None
    out=np.empty_like(x);completed=0;peak=[0.,0.,0.];seams=[];transforms=int(cache)
    for a in range(0,len(x),block):
        b=min(a+block,len(x));z=x[a:b]
        if reset:zi.fill(0);v=0.;hist.fill(0)
        try:
            q,zi=signal.sosfilt(sos,z.astype(float),zi=zi);q=quant(q)
            d,v=continuous_compress(q,s,v)
            ext=np.concatenate((hist,d.astype(float)));hist=ext[-(len(h)-1):].copy()
            if not cache:H=fft.rfft(h,nfft);transforms+=1
            wet=fft.irfft(fft.rfft(ext,nfft)*H,nfft)[len(h)-1:len(h)-1+len(d)]
            y=quant((1-s.wet)*d.astype(float)+s.wet*wet)
        except ArithmeticError:
            return x.copy(),dict(status='ABSTAIN',reason='STAGE_OUTPUT_RANGE',completed_blocks=completed,input=before,output=w.fp(x),selected=False,reset=reset,settings=asdict(s),ir=ir,block=block,scope='GENERATED_FIXTURES_ONLY',execution_authority=False)
        out[a:b]=y;completed+=1
        peak=[max(p,float(np.max(abs(z)))) for p,z in zip(peak,(q,d,y))]
        if a:seams.append(a)
    if before!=w.fp(x) or ir!=w.fp(original_h):raise ValueError('mutated input')
    return out,dict(status='RENDERED',reason='OK',selected=not reset,input=before,output=w.fp(out),ir=ir,settings=asdict(s),block=block,completed_blocks=completed,seams=seams,stage_peaks=peak,reset=reset,ir_transforms=transforms,nfft=nfft,tail='CROPPED',initial_state='ZERO',scope='GENERATED_FIXTURES_ONLY',execution_authority=False)

def whole(x,h,s):
    """Exact historical methods as independent short-clip control (<=10s)."""
    a=w.mature.butter_pass(x,s.hz,'highpass',s.order)
    if a.status!='RENDERED':return x.copy(),False
    b=w.mature.sample_envelope_compress(a.audio,s.threshold_db,s.ratio,s.attack_ms,s.release_ms)
    if b.status!='RENDERED':return x.copy(),False
    c=w.production.convolution_room(b.audio,h,s.wet)
    return (c.audio,True) if c.status=='RENDERED' else (x.copy(),False)

def reference(x,h,s):
    """Long generated one-shot same-law control. Not existing route admission."""
    a=quant(signal.sosfilt(signal.butter(s.order,s.hz,fs=RATE,btype='highpass',output='sos'),x.astype(float)))
    b,_=continuous_compress(a,s,0.)
    c=signal.oaconvolve(b.astype(float),h.astype(float))[:len(x)]
    return quant((1-s.wet)*b.astype(float)+s.wet*c)

def fixture(i):
    n=[96000,144013,576013,96000][i];t=np.arange(n)/RATE
    if i==3:
        # Large known IR deliberately makes final stage impossible after some blocks.
        x=np.zeros(n,'f4');x[n//2:]=(.9*np.sin(2*np.pi*1500*t[n//2:])).astype('f4');h=np.array([3.9,0.]);s=Settings(ratio=1.,wet=1.)
    else:
        f=[220,310,440][i];a=.17+.15*(1+np.sin(2*np.pi*.67*t))/2
        x=(a*np.sin(2*np.pi*f*t)+.06*np.sin(2*np.pi*2*f*t)+.04*np.cos(2*np.pi*1800*t)).astype('f4')
        for k in range(7000,n-480,24000):x[k:k+480]+=(.12*np.exp(-np.arange(480)/80)*np.cos(np.arange(480)*.8)).astype('f4')
        h=np.zeros([2401,6001,12001][i]);h[0]=1;h[len(h)//3]=.35;h[-1]=-.17;s=Settings(hz=[180.,300.,450.][i])
    return x,h,s

def rmse(a,b):return float(np.sqrt(np.mean((a.astype(float)-b.astype(float))**2)))
def evaluate():
    binding=pins();rows=[]
    for i in range(4):
        x,h,s=fixture(i);block=[12000,24000,8192,12000][i];y,r=run(x,h,s,block)
        if i==3:
            rows.append(dict(case=i,receipt=r,exact_rollback=bool(np.array_equal(x,y))));continue
        ref,ok=whole(x,h,s) if i<2 else (reference(x,h,s),True)
        if not ok:raise ValueError('baseline refusal')
        # Reset control uses identical boundaries and algorithm laws, but drops all history.
        bad,br=run(x,h,s,block,reset=True)
        alt,ar=run(x,h,s,block+307)
        edges=np.unique(np.concatenate([np.arange(max(0,j-240),min(len(x),j+240)) for j in r['seams']]))
        rows.append(dict(case=i,frames=len(x),baseline='historical three actual entrypoints' if i<2 else 'one-shot same-law long control',receipt=r,reset_receipt=br,alt_receipt=ar,reference=w.fp(ref),rmse=rmse(y,ref),max_abs=float(np.max(abs(y.astype(float)-ref))),reset_rmse=rmse(bad,ref),seam_rmse=rmse(y[edges],ref[edges]),reset_seam_rmse=rmse(bad[edges],ref[edges]),alternate_rmse=rmse(y,alt),grid16_peak=float(np.max(abs(signal.resample_poly(y.astype(float),16,1)))),source_unchanged=True))
    return dict(format='audio-kg-r44-block-chain/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',execution_authority=False,quality='NOT_ASSESSED',runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=w.scipy.__version__),source_sha256=w.sha((HERE/'block_chain.py').read_bytes()),bindings=binding,catalog_sha256=w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()),association_sha256=w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()),cases=rows)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);a=p.parse_args();r=evaluate()
    if a.action=='verify':
        assert r==json.loads((HERE/'BLOCK-RESULTS.json').read_text());print('PASS exact 4-case replay')
    else:print(json.dumps(r,indent=2,allow_nan=False))
