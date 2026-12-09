"""Two-role mixture consistency diagnostics and experimental projections.
Reference: Wisdom et al., ICASSP 2019, arXiv:1811.08521.
Power weights are a heuristic, not estimated uncertainty or source truth.
"""
import numpy as np
from scipy.signal import stft,istft
ROUTES=("original","preserve_vocal","equal","tf_power")
def inputs(mix,vocal,other):
    a=[np.asarray(x,dtype=np.float64) for x in (mix,vocal,other)]
    if not (a[0].ndim==2 and a[0].shape[1]==2 and 1024<=len(a[0])<=44100*30 and all(x.shape==a[0].shape and np.isfinite(x).all() and np.max(np.abs(x))<=32 for x in a)):
        raise ValueError("bounded finite stereo 44.1k")
    return a
def rms(x):return float(np.sqrt(np.mean(x*x)))
def ratio(x,y):
    d=rms(y)
    return rms(x)/d if d>1e-9 else None
def project(mix,vocal,other,route):
    m,v,o=inputs(mix,vocal,other)
    if route not in ROUTES:raise ValueError("route")
    if route=="original":return v,o
    err=m-v-o
    if route=="preserve_vocal":u=v
    elif route=="equal":u=v+err*.5
    else:
        def spec(x):return stft(x.T,fs=44100,nperseg=1024,noverlap=768,window="hann",boundary="zeros",padded=True)[2]
        vs,os,es=map(spec,(v,o,err))
        pv=np.sum(abs(vs)**2,axis=0);po=np.sum(abs(os)**2,axis=0)
        w=np.divide(pv,pv+po,out=np.full_like(pv,.5),where=pv+po>1e-24)
        _,correction=istft(es*w[None,:,:],fs=44100,nperseg=1024,noverlap=768,window="hann",input_onesided=True,boundary=True)
        u=v+correction[:,:len(m)].T
    return u,m-u
def diagnostics(mix,vocal,other):
    m,v,o=inputs(mix,vocal,other);e=m-v-o
    local=[]
    for a in range(0,len(m),44100):
        b=min(len(m),a+44100);local.append({"start_sample":a,"end_exclusive":b,"residual_rms":rms(e[a:b]),"mix_rms":rms(m[a:b]),"relative_rms":ratio(e[a:b],m[a:b])})
    # Parseval energy ratio within fixed bands; rectangular whole clip DFT.
    f=np.fft.rfftfreq(len(m),1/44100)
    def energy(x):
        z=abs(np.fft.rfft(x,axis=0))**2;z[1:]*=2
        if len(x)%2==0:z[-1]*=.5
        return z.sum(axis=1)
    me,ee=energy(m),energy(e);bands=[]
    for lo,hi in zip([0,150,500,1500,3000,6000],[150,500,1500,3000,6000,22051]):
        k=(f>=lo)&(f<hi);a=float(me[k].sum());b=float(ee[k].sum())
        bands.append({"lo_hz":lo,"hi_hz":hi,"relative_rms":float(np.sqrt(b/a)) if a>1e-12 else None,"residual_energy_share":b/float(ee.sum()) if ee.sum()>1e-12 else None})
    return {"relative_rms":ratio(e,m),"residual_rms":rms(e),"local":local,"bands":bands,"source_identity":"NOT_ASSESSED"}
def compare(mix,vocal,other):
    m,v,o=inputs(mix,vocal,other);base=diagnostics(m,v,o);routes={}
    for name in ROUTES:
        a,b=project(m,v,o,name)
        routes[name]={"reconstruction_relative_rms":ratio(m-a-b,m),"vocal_change_relative_rms":ratio(a-v,v),"other_change_relative_rms":ratio(b-o,o),"vocal_change_rms":rms(a-v),"other_change_rms":rms(b-o)}
    return {"baseline":base,"routes":routes,"qualification":"DESCRIPTIVE_CANDIDATE_ONLY"}
