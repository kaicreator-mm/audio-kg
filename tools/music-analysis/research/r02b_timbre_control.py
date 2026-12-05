"""Synthetic known-filter control only, not singer identity or real-voice quality."""
import itertools,json,time
import numpy as np

RATE=16000
F0=(110,165,220,330)
LEVEL=(.05,.15,.30)
GRID=np.linspace(300,3000,24)

def signal(f,level,family):
    t=np.arange(RATE)/RATE
    h=np.arange(1, int(4000/f)+1)*f
    centers=((650,1300,2600),(350,2100,3200))[family]
    a=.025+sum(np.exp(-.5*((h-c)/w)**2) for c,w in zip(centers,(140,240,300)))
    x=np.sum(a[:,None]*np.sin(2*np.pi*h[:,None]*t),axis=0)
    return level*x/np.max(np.abs(x))

def descriptors(x,f):
    y=x[:2048]*np.hanning(2048)
    power=np.abs(np.fft.rfft(y))**2
    baseline=np.array([np.log1p(v.mean()) for v in np.array_split(power,24)])
    # Exact 1 second integer-period control, known harmonic bins, oracle F0.
    spec=np.abs(np.fft.rfft(x*np.hanning(len(x))))
    h=np.arange(1,int(4000/f)+1)*f
    env=np.interp(GRID,h,np.log(np.maximum(spec[h.astype(int)],1e-12)))
    env-=env.mean()
    return baseline,env

def dist(a,b):
    return float(np.clip(1-np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b)),0,2))

def evaluate(rows,j):
    same=[];different=[];gain=[]
    for a,b in itertools.combinations(rows,2):
        i,f,l,v=a; k,g,m,w=b
        d=dist(v[j],w[j])
        if i==k:
            same.append(d)
            if f==g:gain.append(d)
        elif f==g and l==m:different.append(d)
    v=dict(within_count=len(same),between_count=len(different),gain_count=len(gain),
           within_median=float(np.median(same)),between_median=float(np.median(different)),
           gain_median=float(np.median(gain)))
    v["ratio"]=v["within_median"]/v["between_median"] if v["between_median"]>0 else None
    return v

def main():
    started=time.perf_counter()
    rows=[(i,f,l,descriptors(signal(f,l,i),f)) for i,f,l in itertools.product(range(2),F0,LEVEL)]
    assert len(rows)==24 and all(np.isfinite(v).all() and np.linalg.norm(v)>0 for *_,ds in rows for v in ds)
    a,b=(evaluate(rows,j) for j in (0,1))
    passed=bool(a["ratio"] is not None and b["ratio"] is not None and b["ratio"]<a["ratio"] and b["gain_median"]<=a["gain_median"]+1e-12)
    elapsed=time.perf_counter()-started
    assert elapsed<=60
    print(json.dumps(dict(format="r02b-synthetic-filter-control/1",numpy=np.__version__,inputs=len(rows),baseline=a,candidate=b,prototype_gate=passed,wall_seconds=elapsed,oracle_f0=True,real_singer_claims=0),allow_nan=False,sort_keys=True))
if __name__=="__main__":main()
