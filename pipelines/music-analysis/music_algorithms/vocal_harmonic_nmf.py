"""Fixed harmonic dictionary nonnegative magnitude factorization.

Not source separation or vocal identity; shared harmonics can be ambiguous.
Input frame magnitude uses the same unpadded 1024/256 STFT geometry as vocal_tf.
"""
import numpy as np

RATE, SIZE, HOP=16000,1024,256

def dictionary(frequencies):
    f=np.asarray(frequencies,dtype=float)
    if f.ndim!=1 or not 1<=len(f)<=128 or not np.isfinite(f).all() or np.any((f<65)|(f>1200)) or len(np.unique(f))!=len(f):
        raise ValueError("unique finite candidate frequencies 65..1200 Hz")
    bins=np.fft.rfftfreq(SIZE,1/RATE)
    d=np.zeros((len(bins),len(f)))
    for i,h in enumerate(f):
        for k in range(1,13):
            if k*h>=RATE/2:break
            d[:,i]+=np.exp(-.5*((bins-k*h)/(RATE/SIZE*.8))**2)/k
    return d/np.linalg.norm(d,axis=0)

def fit(magnitude, frequencies, iterations=80):
    v=np.asarray(magnitude,dtype=float)
    d=dictionary(frequencies)
    if v.ndim!=2 or v.shape[1]!=SIZE//2+1 or not 1<=len(v)<=2048 or not np.isfinite(v).all() or np.any(v<0) or type(iterations)!=int or not 1<=iterations<=200:
        raise ValueError("bounded nonnegative frame magnitude and iterations")
    peak=float(v.max())
    if peak==0:return {"activations":np.zeros((len(v),d.shape[1])),"relative_error":None,"frequencies_hz":np.asarray(frequencies,dtype=float)}
    x=v/peak
    gram=d.T@d
    cross=x@d
    a=np.maximum(cross,1e-12)
    for _ in range(iterations):
        a*=cross/np.maximum(a@gram,1e-12)
    return {"activations":a*peak,"relative_error":float(np.linalg.norm(x-a@d.T)/np.linalg.norm(x)),
            "frequencies_hz":np.asarray(frequencies,dtype=float)}
