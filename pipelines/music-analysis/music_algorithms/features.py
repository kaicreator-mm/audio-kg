"""Shared CQT and beat observations on bounded native mono PCM.

The caller owns source identity and any resampling, reference evaluation and
resource reservation. Neither observations nor beat frames are musical truth.
"""
import numpy as np

def observe(samples,rate,hop=512):
    """Return 12-bin chroma, native beat frames and exact feature hop.
    This route preserves the historical 22050 Hz paired evaluation recipe.
    """
    x=np.asarray(samples)
    if type(rate) is not int or rate!=22050 or type(hop) is not int or hop!=512:
        raise ValueError("qualified recipe geometry")
    if x.ndim!=1 or not 4*rate<=len(x)<=360*rate or not np.isfinite(x).all():
        raise ValueError("bounded finite mono PCM required")
    x=x.astype(np.float32,copy=False)
    if np.sqrt(np.mean(x*x))<1e-5:
        return np.zeros((12,1+len(x)//hop)),[],hop
    import librosa
    chroma=librosa.feature.chroma_cqt(y=x,sr=rate,hop_length=hop)
    _,b=librosa.beat.beat_track(y=x,sr=rate,hop_length=hop)
    beats=sorted(set(int(i)*hop for i in b if 0<=int(i)*hop<len(x)))
    if chroma.shape[0]!=12 or not np.isfinite(chroma).all():
        raise ValueError("feature geometry")
    return chroma,beats,hop
