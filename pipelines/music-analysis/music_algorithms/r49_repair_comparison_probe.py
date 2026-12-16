"""Synthetic known-mask comparison, no real audio qualification.
Run in music_algorithms or with exact P05 subset as ar_exact_subset locally.
"""
import numpy as np
from r49_local_repair_probe import predict, digest
try:
    from .r44_candidates.p05_repair.repair import declick_ar
except ImportError:
    try:
        from r44_candidates.p05_repair.repair import declick_ar
    except ImportError:
        from ar_exact_subset import declick_ar


def estimate(x,a,b,ch,method):
    if method=='ar':
        r=declick_ar(x[:,ch].copy(),[(a,b)])
        return r.audio[a:b] if r.status=='RENDERED' else None
    return predict(x,a,b,ch,method)


def rmse(x):return float(np.sqrt(np.mean(np.asarray(x,dtype=float)**2)))


def proposals(x,a,b,ch):
    n=b-a; locs=(a-1600-n,a-800-n,b+800,b+1600)
    level=rmse(x[a-512:a,ch]); result={}
    for method in ('linear','cubic','ar'):
        errs=[]
        for l in locs:
            z=estimate(x,l,l+n,ch,method)
            if z is None:break
            errs.append(rmse(z-x[l:l+n,ch]))
        if len(errs)!=len(locs) or level<.001 or max(errs)>max(.0001,.04*level):continue
        z=estimate(x,a,b,ch,method)
        if z is None or not np.isfinite(z).all() or np.max(abs(z))>1:continue
        y=x.copy();y[a:b,ch]=z.astype('<f4')
        before=float(np.max(abs(np.diff(x[a-1:b+1,ch].astype(float)))))
        after=float(np.max(abs(np.diff(y[a-1:b+1,ch].astype(float)))))
        if before<.08 or after>.5*before or rmse(y[a:b,ch]-x[a:b,ch])<max(.03,5*max(errs)):continue
        assert y[:a].tobytes()==x[:a].tobytes() and y[b:].tobytes()==x[b:].tobytes() and y[:,1-ch].tobytes()==x[:,1-ch].tobytes()
        result[method]=(max(errs),y)
    return result


def fixtures():
    sr=48000;t=np.arange(sr//2)/sr; rng=np.random.default_rng(4721)
    signals={
        'low_harmonic':.2*np.sin(2*np.pi*137*t)+.06*np.sin(2*np.pi*311*t),
        'mid_harmonic':.2*np.sin(2*np.pi*587*t)+.06*np.sin(2*np.pi*1331*t),
        'high_harmonic':.2*np.sin(2*np.pi*3471*t)+.06*np.sin(2*np.pi*6157*t),
        'very_high':.2*np.sin(2*np.pi*7193*t)+.06*np.sin(2*np.pi*9931*t),
        'chirp':.2*np.sin(2*np.pi*(310*t+1500*t*t)),
        'am':.2*(.6+.4*np.sin(2*np.pi*13*t))*np.sin(2*np.pi*457*t),
        'harmonic_noise':.15*np.sin(2*np.pi*473*t)+.006*rng.standard_normal(len(t)),
        'noise':.06*rng.standard_normal(len(t)),
    }
    for label,v in signals.items():
        clean=np.column_stack((v,.75*v)).astype('<f4')
        for n in (1,4,16,32):
            a=sr//4+37;b=a+n;ch=0
            x=clean.copy();x[a:b,ch]+=(.45*(-1.)**np.arange(n)).astype('<f4')
            yield label,n,x,clean,a,b,ch


def run():
    totals={m:[] for m in ('linear','cubic','ar','interpolation','selected')}; wins={m:0 for m in ('linear','cubic','ar')}; union=0; total=0; counts={}
    for label,n,x,clean,a,b,ch in fixtures():
        pin=digest(x);res=proposals(x,a,b,ch);total+=1;union+=bool(res)
        before=rmse(x[a:b,ch]-clean[a:b,ch]);row={}
        for m,(w,y) in res.items():
            ratio=rmse(y[a:b,ch]-clean[a:b,ch])/before
            totals[m].append(ratio);row[m]=ratio
        inter=[m for m in ('linear','cubic') if m in res]
        if inter:totals['interpolation'].append(row[min(inter,key=lambda m:res[m][0])])
        if res:
            selected=min(res,key=lambda m:res[m][0]);totals['selected'].append(row[selected]);wins[selected]+=1
        counts.setdefault(label, [0,0,0]);counts[label][0]+=bool(inter);counts[label][1]+='ar' in res;counts[label][2]+=bool(res)
        assert digest(x)==pin
        print(label,n,{m:round(v,6) for m,v in row.items()})
    print('total',total,'union',union,'selected',wins)
    for m,vals in totals.items():print(m,'accepted',len(vals),'improved',sum(v<1 for v in vals),'median_ratio',np.median(vals) if vals else None,'worst_ratio',max(vals,default=None))
    print('per_context interpolation/ar/union',counts)

if __name__=='__main__':run()
