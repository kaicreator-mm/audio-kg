"""Whole-mix production candidates: broadband RMS versus frequency-weighted energy.
Digital relative levels on the same 22050Hz retained PCM, not SPL, LUFS or mastering quality.
"""
import math,time,unittest
import numpy as np
RATE=22050
FLOOR=1e-12
def weight(f):
    f=np.asarray(f,dtype=np.float64);s=f*f
    return 12194**2*s*s/((s+20.6**2)*np.sqrt((s+107.7**2)*(s+737.9**2))*(s+12194**2))
def db(p):return None if p<=FLOOR else float(10*math.log10(p))
def summarize(rows):
    out={}
    for j,k in ((2,"rms"),(3,"weighted")):
        a=[q[j] for q in rows if q[j] is not None]
        out[k]=dict(valid=len(a),p10_db=float(np.quantile(a,.1)) if a else None,p90_db=float(np.quantile(a,.9)) if a else None,span_db=float(np.quantile(a,.9)-np.quantile(a,.1)) if a else None)
    pair=[(a[2],b[2],a[3],b[3]) for a,b in zip(rows,rows[1:]) if None not in (a[2],b[2],a[3],b[3])]
    counts=dict(both_change=0,rms_only=0,weighted_only=0,neither=0,direction_conflict=0)
    for a,b,c,d in pair:
        x,y=b-a,d-c;l,r=abs(x)>=6,abs(y)>=6
        counts["both_change" if l and r else "rms_only" if l else "weighted_only" if r else "neither"]+=1
        counts["direction_conflict"]+=int(l and r and x*y<0)
    return dict(blocks=len(rows),paired_transitions=len(pair),changes=counts,**out)
def observe(x,*,spectrum_observer=None):
    x=np.asarray(x)
    if x.ndim!=2 or x.shape[1] not in (1,2) or not RATE<=len(x)<=360*RATE or not np.isfinite(x).all():raise ValueError("whole PCM geometry")
    spans=[(a,min(a+RATE,len(x))) for a in range(0,len(x),RATE)]
    t=time.monotonic();base=[db(float(np.mean(np.square(x[a:b],dtype=np.float64)))) for a,b in spans];s1=time.monotonic()-t
    t=time.monotonic();alt=[];callback_seconds=0.
    for a,b in spans:
        n=b-a;f=np.fft.rfftfreq(n,1/RATE);w=(weight(f)/weight(1000.))**2
        v=np.abs(np.fft.rfft(x[a:b],axis=0))**2;factor=np.full(len(f),2.);factor[0]=1
        if n%2==0:factor[-1]=1
        p=float(np.mean(np.sum(v*(factor*w)[:,None],axis=0)/(n*n)));alt.append(db(p))
        if spectrum_observer is not None:
            tick=time.monotonic();spectrum_observer(a,b,f,np.mean(v*factor[:,None],axis=1)/(n*n));callback_seconds+=time.monotonic()-tick
    s2=max(0.,time.monotonic()-t-callback_seconds)
    rows=[[a,b,l,r] for (a,b),l,r in zip(spans,base,alt)]
    t=time.monotonic();peak=float(np.max(np.abs(x)));power=float(np.mean(np.square(x,dtype=np.float64)));crest=None if power<=FLOOR else 20*math.log10(peak/math.sqrt(power))
    stereo=None
    if x.shape[1]==2:
        l=x[:,0].astype(np.float64);r=x[:,1].astype(np.float64);mid=float(np.mean(((l+r)*.5)**2));side=float(np.mean(((l-r)*.5)**2));stereo=dict(side_energy_fraction=side/(mid+side) if mid+side>FLOOR else None)
    s3=time.monotonic()-t
    return dict(format="audio-kg-r8-production-pair/1",rows=rows,summary=summarize(rows),diagnostics=dict(resampled_sample_peak=peak,crest_db=crest,stereo=stereo),seconds=dict(rms=s1,weighted=s2,diagnostics=s3),scope="RELATIVE_DIGITAL_LEVEL_NOT_LUFS_OR_SPL",truth="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def test_silence(self):
        z=observe(np.zeros((RATE,1)));self.assertIsNone(z["rows"][0][2]);self.assertIsNone(z["rows"][0][3])
    def test_one_khz(self):
        x=.2*np.sin(2*np.pi*1000*np.arange(RATE)/RATE)
        z=observe(x[:,None]);self.assertAlmostEqual(z["rows"][0][2],z["rows"][0][3],places=5)
    def test_low_freq(self):
        x=.2*np.sin(2*np.pi*100*np.arange(RATE)/RATE)
        z=observe(x[:,None]);self.assertLess(z["rows"][0][3],z["rows"][0][2]-15)
    def test_step(self):
        x=np.sin(2*np.pi*1000*np.arange(RATE)/RATE)
        z=observe(np.concatenate((.1*x,.5*x))[:,None]);self.assertEqual(z["summary"]["changes"]["both_change"],1)
    def test_stereo(self):
        x=np.sin(2*np.pi*1000*np.arange(RATE)/RATE);z=observe(np.stack((x,-x),axis=1));self.assertAlmostEqual(z["diagnostics"]["stereo"]["side_energy_fraction"],1.)
    def test_geometry(self):
        with self.assertRaises(ValueError):observe(np.zeros((10,1)))
if __name__=="__main__":unittest.main(verbosity=2)
