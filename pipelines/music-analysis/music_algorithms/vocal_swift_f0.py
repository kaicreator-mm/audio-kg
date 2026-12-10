"""Pinned CPU SwiftF0 adapter. Pitch evidence, not vocal identity."""
import hashlib
import importlib.metadata
import importlib.resources
import numpy as np

MODEL_SHA256="6385e8c2ebc3872e82c9ff5946228de44cd3be77a750ea53698b7dbfe94b0a22"
VERSION="0.3.0"

class SwiftPitch:
    def __init__(self):
        import swift_f0
        if importlib.metadata.version("swift-f0")!=VERSION:
            raise RuntimeError("unexpected SwiftF0 version")
        model=importlib.resources.files("swift_f0").joinpath("model.onnx").read_bytes()
        if hashlib.sha256(model).hexdigest()!=MODEL_SHA256:
            raise RuntimeError("model digest mismatch")
        self.detector=swift_f0.SwiftF0(threads=1,spin=False)
    def infer(self,pcm):
        x=np.asarray(pcm,dtype=np.float32)
        if x.ndim!=1 or not 1024<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:
            raise ValueError("bounded normalized 16 kHz mono PCM")
        r=self.detector.detect(x,16000)
        t=np.asarray(r.timestamps);f=np.asarray(r.pitch_hz);c=np.asarray(r.confidence)
        if t.ndim!=1 or t.shape!=f.shape or t.shape!=c.shape or not np.isfinite(t).all() or not np.isfinite(f).all() or not np.isfinite(c).all() or np.any((c<0)|(c>1)) or np.any(f<=0):
            raise RuntimeError("invalid model output")
        ticks=np.rint(t*16000).astype(int)
        if len(ticks)==0 or ticks[0]<0 or ticks[-1]>=len(x) or np.any(np.diff(ticks)<=0):
            raise RuntimeError("invalid clock")
        return {"rows":[(int(i),float(h) if q>=.5 else 0.) for i,h,q in zip(ticks,f,c)],
                "confidence":c.tolist(),"raw_pitch_hz":f.tolist(),"sample_rate":16000,
                "model_sha256":MODEL_SHA256,"identity":"NOT_ASSESSED"}
