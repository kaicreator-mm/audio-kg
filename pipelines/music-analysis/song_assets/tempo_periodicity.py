"""Independent bounded spectral-flux periodicity candidates, not beat truth."""
import numpy as np
from scipy import signal

def candidates(pcm,rate):
    # Bounded 30s blocks; avoid whole-track spectrogram allocation.
    # Mix channel magnitudes after separate-channel STFT to avoid cancellation.
    hop=max(1,round(rate*512/44100))
    fft=max(2*hop,round(rate*2048/44100))
    fps=rate/hop
    flux=[]
    for start in range(0,len(pcm),30*rate):
        block=pcm[start:start+30*rate]
        if len(block)<fft:continue
        _,_,z=signal.stft(block.T,fs=rate,nperseg=fft,noverlap=fft-hop,axis=-1)
        mag=np.mean(np.abs(z),axis=0)
        f=np.maximum(0,np.diff(np.log1p(1000*mag),axis=1)).mean(axis=0)
        flux.append(f)
    if not flux:return []
    x=np.concatenate(flux);x=x-x.mean()
    ac=signal.correlate(x,x,mode="full",method="fft")[len(x)-1:]
    if ac[0]<=1e-12:return []
    ac=ac/ac[0]
    peaks,_=signal.find_peaks(ac)
    peaks=[int(i) for i in peaks if i>0 and 60<=60*fps/i<=190 and ac[i]>=.1]
    return [{"bpm":round(60*fps/i,3),"autocorrelation":round(float(ac[i]),6)} for i in sorted(peaks,key=lambda i:(-ac[i],i))[:5]]
