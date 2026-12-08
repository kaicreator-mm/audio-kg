"""R6 independent mixed-signal pitch candidates on matched frames, not vocal melody.
Both routes use identical 2048 sample windows, hop512, 80–1000Hz range.
"""
import math,time,unittest
import numpy as np
from scipy import signal
RATE=22050
FRAME=2048
HOP=512
MIN=80.
MAX=1000.
def need(ok,msg):
    if not ok:raise ValueError(msg)
def geometry(x):
    x=np.asarray(x,dtype=np.float32)
    need(x.ndim==1 and len(x)==20*RATE and np.isfinite(x).all(),"finite 20s mono")
    return x
def pyin(x):
    import librosa
    f,voiced,prob=librosa.pyin(x,fmin=MIN,fmax=MAX,sr=RATE,frame_length=FRAME,hop_length=HOP,center=False)
    return [round(float(h),4) if bool(v) and np.isfinite(h) and MIN<=h<=MAX and np.isfinite(p) and p>=.5 else None for h,v,p in zip(f,voiced,prob)]
def spectral(x):
    # Harmonic salience with interpolated FFT magnitude and explicit ambiguity.
    # A strong fundamental bin is required: deliberately abstains on missing fundamentals.
    windows=np.lib.stride_tricks.sliding_window_view(x,FRAME)[::HOP]
    nfft=8192; bins=np.arange(nfft//2+1)*RATE/nfft
    grid=MIN*2**(np.arange(int(48*np.log2(MAX/MIN))+1)/48)
    out=[]
    taper=signal.windows.hann(FRAME,sym=False)
    for block in windows:
        if np.sqrt(np.mean(block*block))<1e-5:out.append(None);continue
        mag=np.abs(np.fft.rfft((block-np.mean(block))*taper,n=nfft))
        peak=float(np.max(mag))
        if peak<=1e-9:out.append(None);continue
        base=np.interp(grid,bins,mag)/peak
        # Fundamental strength plus sublinear higher harmonic support.
        scores=base.copy()
        for h in range(2,6):scores+=np.interp(h*grid,bins,mag)/peak/h
        eligible=np.where(base>=.18,scores,-np.inf)
        k=int(np.argmax(eligible))
        if not np.isfinite(eligible[k]) or base[k]<.25:out.append(None);continue
        mask=np.abs(1200*np.log2(grid/grid[k]))>100
        if np.any(mask) and np.max(eligible[mask])>=.92*eligible[k]:out.append(None);continue
        out.append(round(float(grid[k]),4))
    return out
def summarize(a,b):
    need(len(a)==len(b) and bool(a),"same frame grid")
    both=agree=octave=left=right=neither=0
    for f,g in zip(a,b):
        for v in (f,g):need(v is None or type(v) in (int,float) and math.isfinite(v) and MIN<=v<=MAX,"pitch range")
        if f is None and g is None:neither+=1
        elif f is None:right+=1
        elif g is None:left+=1
        else:
            both+=1;c=abs(1200*math.log2(f/g));agree+=int(c<=50);octave+=int(abs(c-1200)<=50)
    return dict(frames=len(a),both_candidate=both,within_50_cents=agree,octave_difference=octave,other_difference=both-agree-octave,pyin_only=left,spectral_only=right,both_abstain=neither,pyin_candidates=both+left,spectral_candidates=both+right,truth="NOT_ASSESSED")
def observe(x):
    x=geometry(x)
    t=time.monotonic();a=pyin(x);s1=time.monotonic()-t
    t=time.monotonic();b=spectral(x);s2=time.monotonic()-t
    need(len(a)==len(b)==1+(len(x)-FRAME)//HOP,"matched pitch geometry")
    return dict(format="audio-kg-r6-mix-pitch-pair/1",frames=[[FRAME//2+i*HOP,f,g] for i,(f,g) in enumerate(zip(a,b))],summary=summarize(a,b),seconds=dict(pyin=s1,spectral=s2),scope="MIX_PITCH_CANDIDATES_NOT_VOCAL_MELODY",truth="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def test_spectral_silence(self):
        self.assertTrue(all(x is None for x in spectral(np.zeros(20*RATE,dtype=np.float32))))
    def test_spectral_tone(self):
        x=.2*np.sin(2*np.pi*220*np.arange(20*RATE)/RATE)
        a=spectral(x);v=[h for h in a if h is not None]
        self.assertGreater(len(v),.95*len(a));self.assertTrue(all(abs(1200*math.log2(h/220))<=50 for h in v))
    def test_pair(self):
        z=summarize([220,220,None,330,None,330],[220,440,220,None,None,400])
        self.assertEqual([z[k] for k in ("within_50_cents","octave_difference","other_difference","pyin_only","spectral_only","both_abstain")],[1,1,1,1,1,1])
    def test_matched_synthetic(self):
        x=.2*np.sin(2*np.pi*220*np.arange(20*RATE)/RATE)
        z=observe(x)
        self.assertEqual(z["summary"]["frames"],1+(len(x)-FRAME)//HOP)
        self.assertGreater(z["summary"]["within_50_cents"],.8*z["summary"]["frames"])
    def test_geometry(self):
        with self.assertRaises(ValueError):geometry(np.zeros(10))
if __name__=="__main__":unittest.main(verbosity=2)
