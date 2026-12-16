"""Known synthetic clipping only; no clipping detector or real-media authority."""
import hashlib
import numpy as np
try:
    from .r44_candidates.p05_repair.repair import declip_project
except ImportError:
    try:
        from r44_candidates.p05_repair.repair import declip_project
    except ImportError:
        from declip_exact_subset import declip_project


def fixtures():
    t=np.arange(24000)/48000
    rng=np.random.default_rng(9405)
    signals={
        'low':np.sin(2*np.pi*173*t),
        'mid':.8*np.sin(2*np.pi*1379*t)+.2*np.sin(2*np.pi*221*t),
        'upper':.8*np.sin(2*np.pi*4901*t)+.2*np.sin(2*np.pi*383*t),
        'out_of_band':.8*np.sin(2*np.pi*7907*t)+.2*np.sin(2*np.pi*317*t),
        'chirp':np.sin(2*np.pi*(400*t+3600*t*t)),
        'noisy':.7*np.sin(2*np.pi*587*t)+.15*rng.standard_normal(len(t)),
    }
    for name,v in signals.items():
        clean=(.92*v/np.max(np.abs(v))).astype(np.float32)
        for ceiling in (.8,.85,.9):
            yield name,ceiling,clean,np.clip(clean,-ceiling,ceiling)


def rmse(x):return float(np.sqrt(np.mean(np.asarray(x,dtype=float)**2)))


def run():
    totals={c:[] for c in (2000,4000,6000)}
    counts={}; reasons={}; total=0
    for name,ceiling,clean,x in fixtures():
        pin=hashlib.sha256(x.tobytes()).hexdigest(); mask=np.abs(clean)>ceiling
        before=rmse(x[mask]-clean[mask]);total+=1
        for cutoff in totals:
            r=declip_project(x,ceiling,cutoff,40)
            assert hashlib.sha256(x.tobytes()).hexdigest()==pin
            key=(name,cutoff);counts.setdefault(key,[0,0,0])
            if r.status=='RENDERED':
                # Preserve exactly non-rail samples; check synthetic true mask separately.
                assert r.audio[np.abs(x)<ceiling-2e-6].tobytes()==x[np.abs(x)<ceiling-2e-6].tobytes()
                ratio=rmse(r.audio[mask]-clean[mask])/before
                leakage=int(np.count_nonzero(r.audio[~mask]!=x[~mask]))
                totals[cutoff].append((ratio,leakage));counts[key][0]+=1;counts[key][1]+=ratio<1-1e-6;counts[key][2]+=ratio>1+1e-6
                print(name,ceiling,cutoff,r.status,'ratio',round(ratio,8),'outside_truth_changes',leakage)
            else:
                assert r.audio.tobytes()==x.tobytes();reasons[r.reason]=reasons.get(r.reason,0)+1
                print(name,ceiling,cutoff,r.status,r.reason)
    print('sources',total,'calls',total*len(totals),'refusals',reasons)
    for c,vals in totals.items():
        a=np.array([r for r,l in vals]);print(c,'rendered',len(vals),'improved',int(np.sum(a<1-1e-6)),'worse',int(np.sum(a>1+1e-6)),'median',float(np.median(a)),'worst',float(np.max(a)),'outside_truth_changes',sum(l for r,l in vals))
    print('per_context',counts)
    t=np.arange(24000)/48000
    for label,x,ceil,want in [('wrong_ceiling',(.9*np.sin(2*np.pi*440*t)).astype(np.float32),.8,'CEILING_MISMATCH'),('no_mask',(.2*np.sin(2*np.pi*440*t)).astype(np.float32),.8,'NO_MASK'),('dense',np.full(24000,.8,dtype=np.float32),.8,'MASK_SUPPORT')]:
        r=declip_project(x,ceil);assert r.reason==want and r.audio.tobytes()==x.tobytes();print('guard',label,r.reason)

if __name__=='__main__':run()
