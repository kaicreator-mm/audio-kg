"""R8.2 development-only matched tool comparison: SciPy STFT vs existing CQT.
Same retained PCM, fixed windows and classifier. No production qualification.
"""
import hashlib
import json
import os
import pathlib
import sys
import time
import unittest
import numpy as np
from scipy import signal

RATE=22050
HOP=512
NFFT=4096
TASKS=(5,6,8)

def stft_chroma(samples,*,whole=False):
    x=np.asarray(samples)
    if type(whole) is not bool or x.ndim!=1 or not 4*RATE<=len(x)<=(360 if whole else 30)*RATE or not np.isfinite(x).all():
        raise ValueError("bounded finite mono PCM")
    f,t,z=signal.stft(x.astype(np.float32,copy=False),fs=RATE,nperseg=NFFT,
        noverlap=NFFT-HOP,boundary="zeros",padded=True)
    mag=np.abs(z)
    valid=(f>=55)&(f<=2000)
    pitches=np.rint(69+12*np.log2(f[valid]/440)).astype(int)%12
    c=np.zeros((12,mag.shape[1]),dtype=np.float64)
    for note in range(12):
        c[note]=mag[valid][pitches==note].sum(axis=0)
    c=c[:,:1+len(x)//HOP]
    scale=c.max(axis=0)
    np.divide(c,scale,out=c,where=scale>0)
    if not np.isfinite(c).all() or c.shape!=(12,1+len(x)//HOP):
        raise ValueError("STFT feature geometry")
    return c

def summarize(rows,n):
    if not rows or rows[0][0]!=0 or rows[-1][1]!=n or any(a[1]!=b[0] for a,b in zip(rows,rows[1:])):
        raise ValueError("fixed interval mismatch")
    labeled=sum(b-a for a,b,v in rows if v is not None)
    return dict(windows=len(rows),labeled_frames=labeled,total_frames=n,coverage=labeled/n)

def observed(w,n):
    if n not in TASKS:
        raise ValueError("bounded dev-only scope")
    from music_algorithms import channel,features,harmony
    import v02_r1_retained as retained
    r,old,x,mp=retained.load(w,n,0)
    mono,projection=channel.mean_mono(x)
    if projection["retained_energy_ratio"] is not None and projection["retained_energy_ratio"]<.1:
        raise ValueError("mono cancellation")
    t=time.monotonic()
    cqt,beats,hop=features.observe(mono,RATE)
    cqt_seconds=time.monotonic()-t
    pin=hashlib.sha256(np.ascontiguousarray(cqt).tobytes()).hexdigest()
    if pin!=old["feature"]["sha256"] or hop!=HOP:
        raise ValueError("historical feature drift")
    starts=list(range(0,len(mono),2*RATE))
    windows=list(zip(starts,starts[1:]+[len(mono)]))
    baseline=harmony.predict_chords(cqt,windows,HOP)
    t=time.monotonic()
    alt=stft_chroma(mono)
    alt_seconds=time.monotonic()-t
    candidate=harmony.predict_chords(alt,windows,HOP)
    if [(a,b) for a,b,_ in baseline]!=[(a,b) for a,b,_ in candidate]:
        raise ValueError("paired interval drift")
    return dict(ordinal=n,source_sha256=r["source_sha256"],interval=r["interval"],
        original_seal_sha256=r["seal"]["seal_sha256"],baseline_feature_sha256=pin,
        alternative_feature_sha256=hashlib.sha256(np.ascontiguousarray(alt).tobytes()).hexdigest(),
        baseline=summarize(baseline,len(mono)),alternative=summarize(candidate,len(mono)),
        disagreement_frames=sum(b-a for (a,b,v),(_,_,z) in zip(baseline,candidate) if v!=z),
        baseline_feature_and_beat_seconds=cqt_seconds,alternative_feature_only_seconds=alt_seconds,
        independent_accuracy="NOT_ASSESSED",acceptedClaims=0,native_decodes=0,resample_calls=0)

class Tests(unittest.TestCase):
    def test_silence(self):
        c=stft_chroma(np.zeros(4*RATE))
        self.assertEqual(c.shape,(12,1+4*RATE//HOP))
        self.assertFalse(c.any())
    def test_a440(self):
        t=np.arange(4*RATE)/RATE
        c=stft_chroma(np.sin(2*np.pi*440*t))
        self.assertEqual(int(np.argmax(c[:,5:-5].mean(axis=1))),9)
    def test_invalid(self):
        for x in (np.zeros(4),np.zeros((4*RATE,2)),np.full(4*RATE,np.nan)):
            with self.assertRaises(ValueError):stft_chroma(x)
    def test_coverage(self):
        self.assertEqual(summarize([(0,5,None),(5,10,(0,"maj"))],10)["coverage"],.5)
        with self.assertRaises(ValueError):summarize([(0,3,None),(5,10,None)],10)
    def test_scope(self):
        with self.assertRaises(ValueError):observed(pathlib.Path("."),21)

if __name__=="__main__":
    if sys.argv[1]=="test":
        unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:
        print(json.dumps(observed(pathlib.Path(sys.argv[1]),int(sys.argv[2])),allow_nan=False,sort_keys=True))
