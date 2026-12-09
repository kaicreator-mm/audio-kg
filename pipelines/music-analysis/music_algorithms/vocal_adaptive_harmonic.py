"""Harmonic envelope bank with grouped NNLS activations.
A spectral representation, not a vocal classifier or source separator.
"""
import numpy as np
from .vocal_harmonic_nmf import dictionary, RATE, SIZE

def bank(frequencies):
    fixed=dictionary(frequencies)
    f=np.asarray(frequencies,dtype=float)
    bins=np.fft.rfftfreq(SIZE,1/RATE)
    atoms=[]
    for i,h in enumerate(f):
        atoms.append(fixed[:,i])
        for shape in ("steep","resonant"):
            a=np.zeros_like(bins)
            for k in range(1,13):
                hz=k*h
                if hz>=RATE/2:break
                w=k**-1.8 if shape=="steep" else (0.18+2*np.exp(-.5*((hz-1800)/450)**2))/k**.35
                a+=w*np.exp(-.5*((bins-hz)/(RATE/SIZE*.8))**2)
            atoms.append(a/np.linalg.norm(a))
    return np.stack(atoms,axis=1)

def fit(magnitude,frequencies,iterations=80):
    d=bank(frequencies)
    v=np.asarray(magnitude,dtype=float)
    if v.ndim!=2 or v.shape[1]!=SIZE//2+1 or not 1<=len(v)<=2048 or not np.isfinite(v).all() or np.any(v<0) or type(iterations)!=int or not 1<=iterations<=200:
        raise ValueError("invalid magnitude or iterations")
    peak=float(v.max())
    if peak==0:return {"activations":np.zeros((len(v),len(frequencies))),"relative_error":None}
    x=v/peak;gram=d.T@d;cross=x@d;a=np.maximum(cross,1e-12)
    for _ in range(iterations):a*=cross/np.maximum(a@gram,1e-12)
    # Sum atom amplitudes; scale differs from fixed dictionary, hence compare actual readout.
    return {"activations":a.reshape(len(v),len(frequencies),3).sum(axis=2)*peak,
            "relative_error":float(np.linalg.norm(x-a@d.T)/np.linalg.norm(x))}
