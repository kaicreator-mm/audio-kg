"""Independent multiband energy-envelope pulse-grid candidate, not beat truth."""
import numpy as np
from scipy import signal, ndimage
import unittest
RATE=22050
HOP=220

def observe(pcm,rate):
    x=np.asarray(pcm,dtype=np.float64)
    if rate!=RATE or x.ndim!=2 or x.shape[1] not in (1,2) or len(x)!=20*rate or not np.isfinite(x).all():
        raise ValueError('exact 20s finite retained PCM')
    empty=dict(state='ABSTAIN',reason='INSUFFICIENT_ENERGY',candidates=[],grid=[],truth='NOT_ASSESSED')
    if np.sqrt(np.mean(x*x))<1e-5:return empty
    n=len(x)//HOP; env=[]
    for lo,hi in ((40,180),(180,1800),(1800,8000)):
        sos=signal.butter(2,[lo,hi],btype='bandpass',fs=rate,output='sos')
        y=signal.sosfilt(sos,x,axis=0)[:n*HOP]
        power=np.mean(y.reshape(n,HOP,x.shape[1])**2,axis=(1,2))
        rms=np.sqrt(power); scale=np.quantile(rms,.9)
        if scale<1e-7:continue
        z=np.log1p(10*rms/scale)
        novelty=np.maximum(0,np.diff(z,prepend=z[0])); cap=np.quantile(novelty,.99)
        if cap>1e-8:env.append(np.minimum(novelty/cap,1.))
    if not env:return empty
    y=ndimage.gaussian_filter1d(np.mean(env,axis=0),1.)
    v=y-y.mean(); ac=signal.correlate(v,v,mode='full',method='fft')[len(v)-1:]
    if ac[0]<=1e-10:return empty
    ac/=ac[0]; fps=rate/HOP
    lags=[int(k) for k in signal.find_peaks(ac)[0] if k>0 and 60<=60*fps/k<=190 and ac[k]>=.12]
    lags=sorted(lags,key=lambda k:(-ac[k],k))[:5]
    candidates=[dict(bpm=float(60*fps/k),autocorrelation=float(ac[k])) for k in lags]
    out=dict(state='ABSTAIN',reason='WEAK_PERIODICITY',candidates=candidates,grid=[],truth='NOT_ASSESSED')
    if not lags or ac[lags[0]]<.22:return out
    k=lags[0]
    if any((abs(j/k-2)<=.12 or abs(j/k-.5)<=.06) and ac[k]-ac[j]<=.10 for j in lags[1:]):
        out['reason']='HALF_DOUBLE_AMBIGUITY';return out
    phase=max(range(k),key=lambda p:(float(np.mean(y[p::k])),-p))
    positions=list(range(phase,n,k)); floor=float(np.quantile(y,.65)); radius=max(1,round(.07*fps))
    supported=sum(float(np.max(y[max(0,p-radius):min(n,p+radius+1)]))>floor for p in positions)
    if len(positions)<4 or supported/len(positions)<.65:
        out['reason']='WEAK_PHASE_SUPPORT';return out
    return dict(state='CANDIDATE_GRID',reason='PERIODIC_ENERGY_GRID',candidates=candidates,grid=[p*HOP for p in positions],phase_support=supported/len(positions),truth='NOT_ASSESSED')

class Tests(unittest.TestCase):
    def test_silence(self):
        self.assertEqual(observe(np.zeros((20*RATE,1)),RATE)['state'],'ABSTAIN')
    def test_geometry(self):
        for x,r in [(np.zeros((10,1)),RATE),(np.zeros((20*RATE,1)),48000)]:
            with self.assertRaises(ValueError):observe(x,r)
    def test_regular_click(self):
        x=np.zeros((20*RATE,2));rng=np.random.default_rng(42)
        click=rng.normal(size=800)*np.exp(-np.arange(800)/120.)
        for p in range(RATE//4,len(x)-800,RATE//2):x[p:p+800,:]=click[:,None]
        z=observe(x,RATE);self.assertTrue(z['candidates']);self.assertTrue(any(abs(p['bpm']-120)<4 for p in z['candidates']));self.assertEqual(z['truth'],'NOT_ASSESSED')
        self.assertEqual(z,observe(x,RATE))
    def test_stationary(self):
        z=observe(np.ones((20*RATE,1)),RATE);self.assertEqual(z['state'],'ABSTAIN')
if __name__=='__main__':unittest.main(verbosity=2)
