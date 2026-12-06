"""Versioned frame interface for the same fixed pYIN recipe.

Historical pitch.py stays immutable for existing capability pins.
This route invokes pYIN once; no second search or model.
"""
import numpy as np

def pyin_frames(samples,rate):
    """Expose the original fixed-window pYIN frames without a second DSP call."""
    x=np.asarray(samples)
    if type(rate) is not int or rate!=16000 or x.shape!=(16000,) or not np.isfinite(x).all():
        raise ValueError("one-second 16kHz mono PCM required")
    import librosa
    hz,v,_=librosa.pyin(x,sr=rate,fmin=65,fmax=1200,frame_length=2048,hop_length=512,center=False)
    mask=v & np.isfinite(hz)
    return hz,mask
