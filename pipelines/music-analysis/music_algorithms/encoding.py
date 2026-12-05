"""Local deterministic PCM16 WAV encoding. No provider, storage or SAP dependency."""
import io
import wave
import numpy as np

CAP=192*1024**2
def encode_pcm16(samples,rate,*,max_bytes=CAP):
    """Native frames x channels, float32 linear full scale. No rate conversion.
    Quantization: nearest ties-even after scaling by 32768, clipped int16.
    Returns encoded bytes and measured quantization/clipping diagnostics.
    """
    if type(rate) is not int or not 8000<=rate<=192000:
        raise ValueError("encoding rate")
    if not isinstance(samples,np.ndarray) or samples.dtype!=np.dtype("<f4") or samples.ndim!=2 or samples.shape[1] not in (1,2) or not len(samples) or not np.isfinite(samples).all():
        raise ValueError("encoding PCM geometry")
    n,ch=samples.shape
    if type(max_bytes) is not int or not 44+n*ch*2<=max_bytes<=CAP:
        raise ValueError("encoding byte bound")
    scaled=np.rint(np.clip(samples.astype(np.float64),-1.,1.)*32768.)
    clipped=int(np.count_nonzero((samples < -1.) | (scaled > 32767)))
    q=np.clip(scaled,-32768,32767).astype("<i2")
    out=io.BytesIO()
    with wave.open(out,"wb") as f:
        f.setnchannels(ch);f.setsampwidth(2);f.setframerate(rate);f.writeframes(q.tobytes())
    raw=out.getvalue()
    if len(raw)!=44+n*ch*2:raise ValueError("encoding byte geometry")
    with wave.open(io.BytesIO(raw),"rb") as f:
        if (f.getframerate(),f.getnframes(),f.getnchannels(),f.getsampwidth(),f.getcomptype())!=(rate,n,ch,2,"NONE") or f.readframes(n)!=q.tobytes():
            raise ValueError("encoding readback")
    return raw,dict(format="pcm16-wav/1",sample_rate_hz=rate,frame_count=n,channels=ch,
                    rounding="nearest ties-even; scale 32768; saturate int16",clipped_samples=clipped,
                    numpy=np.__version__)
