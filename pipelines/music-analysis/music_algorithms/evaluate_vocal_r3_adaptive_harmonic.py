"""Predetermined waveform comparison and real descriptive reconstruction."""
import numpy as np
import time
from .vocal_tf import analyze
from .vocal_harmonic_nmf import fit as fixed
from .vocal_adaptive_harmonic import fit as adaptive
from .vocal_multi_f0 import from_activations,framewise
from .evaluate_vocal_r3_multi_f0 import GRID,count

def compare(pcm,truth=None):
    z=analyze(pcm);v=abs(z["stft"]);out={}
    for name,fun in (("fixed",fixed),("adaptive",adaptive)):
        t=time.monotonic();q=fun(v,GRID);pred=framewise(from_activations(q["activations"],GRID));elapsed=time.monotonic()-t
        out[name]={"relative_error":q["relative_error"],"seconds":elapsed,"cardinality":[sum(len(s)==k for s in pred) for k in range(3)]}
        if truth is not None:out[name]["counts"]=count(truth,pred)
    return out

def run():
    rng=np.random.default_rng(3769);t=np.arange(16000)/16000;rows=[]
    for shape in ("ordinary","steep","resonant","odd_only"):
        for mixture in ("single","weak","octave"):
            for noise in (None,10):
                a,b=183.2,286.3 if mixture!="octave" else 366.4
                def wave(f,shape):
                    w=[]
                    for k in range(1,13):
                        hz=k*f
                        amp=1/k if shape=="ordinary" else k**-1.65 if shape=="steep" else (.2+2*np.exp(-.5*((hz-1650)/520)**2))/k**.45 if shape=="resonant" else (1/k if k%2 else 0)
                        w.append(amp*np.sin(2*np.pi*hz*t+rng.uniform(0,2*np.pi)))
                    x=sum(w);return x/np.sqrt(np.mean(x*x))
                x=wave(a,shape)
                if mixture!="single":x+=.18*wave(b,"ordinary")
                if noise is not None:
                    n=rng.normal(size=len(t));x+=n*np.linalg.norm(x)/np.linalg.norm(n)*10**(-noise/20)
                truth=[[a] if mixture=="single" else [a,b] for _ in analyze(x)["centers_samples"]]
                rows.append({"shape":shape,"mixture":mixture,"snr_db":noise,"routes":compare(x,truth)})
    return rows
