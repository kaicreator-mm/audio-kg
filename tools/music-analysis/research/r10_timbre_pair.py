"""Matched full-mix spectral distribution and cepstral change proxies.
Reuse R8 one-second unweighted channel-mean power spectrum. Not instruments or stems.
"""
import math,time,unittest
import numpy as np
from scipy.fft import dct
RATE=22050
BANDS=np.asarray([0,125,250,500,1000,2000,4000,8000,11026])
THRESHOLD=(.25,1.0)
def summarize(rows):
    c=dict(both=0,band_only=0,cepstral_only=0,neither=0,abstain=0)
    for _,_,a,b in rows[1:]:
        if a is None or b is None:c["abstain"]+=1
        else:
            l=a>=THRESHOLD[0];r=b>=THRESHOLD[1]
            c["both" if l and r else "band_only" if l else "cepstral_only" if r else "neither"]+=1
    return dict(blocks=len(rows),transitions=max(0,len(rows)-1),counts=c)
def distribution(f,p):
    z=np.bincount(np.clip(np.searchsorted(BANDS,f,side="right")-1,0,7),weights=p,minlength=8)
    return z/z.sum()
def cepstrum(f,p):
    mel=2595*np.log10(1+f/700)
    edges=np.linspace(0,2595*np.log10(1+11025/700),26)
    z=np.bincount(np.clip(np.searchsorted(edges,mel,side="right")-1,0,24),weights=p,minlength=25)
    z=z/z.sum()
    return dct(np.log(np.maximum(z,1e-8)),norm="ortho")[1:13]
def js(a,b):
    m=(a+b)/2
    def kl(x):
        v=x>0;return float(np.sum(x[v]*np.log2(x[v]/m[v])))
    return math.sqrt(max(0.,min(1.,(kl(a)+kl(b))/2)))
class Pair:
    def __init__(self):
        self.rows=[];self.prev=None;self.seconds=dict(band=0.,cepstral=0.)
    def add(self,a,b,f,p):
        if not (0<=a<b and b-a<=RATE and (not self.rows and a==0 or self.rows and a==self.rows[-1][1]) and np.isfinite(p).all() and np.all(p>=0)):raise ValueError("matched spectrum")
        if p.sum()<=1e-12:self.prev=None;self.rows.append([a,b,None,None]);return
        t=time.monotonic();l=distribution(f,p);x=None if self.prev is None else js(l,self.prev[0]);self.seconds["band"]+=time.monotonic()-t
        t=time.monotonic();r=cepstrum(f,p);y=None if self.prev is None else float(np.linalg.norm(r-self.prev[1])/math.sqrt(len(r)));self.seconds["cepstral"]+=time.monotonic()-t
        self.prev=(l,r);self.rows.append([a,b,x,y])
    def finish(self):
        return dict(format="audio-kg-r10-timbre-pair/1",rows=self.rows,summary=summarize(self.rows),seconds=self.seconds,scope="MIX_SPECTRAL_CHANGE_NOT_INSTRUMENT_IDENTITY",truth="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def fixture(self):
        f=np.fft.rfftfreq(RATE,1/RATE);p=np.zeros(len(f));p[100]=1.;return f,p
    def test_gain_invariance(self):
        f,p=self.fixture();q=Pair();q.add(0,RATE,f,p);q.add(RATE,2*RATE,f,10*p);self.assertEqual(q.finish()["summary"]["counts"]["neither"],1)
    def test_change(self):
        f,p=self.fixture();q=Pair();q.add(0,RATE,f,p);q.add(RATE,2*RATE,f,np.roll(p,1900));self.assertEqual(q.finish()["summary"]["counts"]["both"],1)
    def test_gap(self):
        f,p=self.fixture();q=Pair();q.add(0,RATE,f,p);q.add(RATE,2*RATE,f,p*0);q.add(2*RATE,3*RATE,f,p);self.assertEqual(q.finish()["summary"]["counts"]["abstain"],2)
    def test_grid(self):
        f,p=self.fixture();q=Pair()
        with self.assertRaises(ValueError):q.add(1,RATE,f,p)
    def test_shared_fft(self):
        import r8_production_pair as prod
        x=.1*np.sin(2*np.pi*500*np.arange(2*RATE)/RATE)[:,None];q=Pair();a=prod.observe(x);b=prod.observe(x,spectrum_observer=q.add)
        for k in ("rows","summary","diagnostics"):self.assertEqual(a[k],b[k])
        self.assertEqual(q.finish()["summary"]["counts"]["neither"],1)
if __name__=="__main__":unittest.main(verbosity=2)
