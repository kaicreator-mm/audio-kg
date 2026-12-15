"""Observation-only temporal grouping, retaining full candidate footprints."""
import tempfile
import numpy as np
from r49_transient_multipeak_probe import enumerate_events
from r49_transient_codec_probe import fixtures, roundtrip


def clusters(events, rate, gap_ms=1.):
    gap=max(1, round(rate*gap_ms/1000))
    out=[]
    for ch in (0,1):
        seq=sorted((p,v) for p,c,v in events if c==ch)
        group=[]
        for p,v in seq:
            if group and p-group[-1][0]>gap:
                out.append(pack(group,ch)); group=[]
            group.append((p,v))
        if group:out.append(pack(group,ch))
    return out


def pack(group,ch):
    peak=max(group,key=lambda z:z[1])[0]
    return (group[0][0],group[-1][0],ch,peak,len(group))


def score(groups,truth,tol):
    # Count coverage separately from unambiguous localization: a cluster
    # spanning two injections cannot count as two resolved events.
    hits=set(); resolved=set(); unmatched=0; merged=0
    for a,b,c,p,n in groups:
        matched=[i for i,(q,d) in enumerate(truth) if c==d and a-tol<=q<=b+tol]
        hits.update(matched)
        if not matched:unmatched+=1
        elif len(matched)>1:merged+=1
        elif abs(p-truth[matched[0]][0])<=tol:resolved.add(matched[0])
    return np.array([len(truth),len(groups),len(hits),len(resolved),unmatched,merged],dtype=int)


def new_fixtures(sr):
    t=np.arange(2*sr)/sr
    b=.09*np.sin(2*np.pi*193*t)+.06*np.sin(2*np.pi*1279*t)
    x=np.column_stack((b,.7*b)).astype('<f4');p=sr//2
    y=x.copy();u=np.arange(round(.06*sr))/sr
    y[p:p+len(u),0]+=.6*np.exp(-65*u)*np.sin(2*np.pi*(4300*u+20000*u*u))
    yield 'clean_chirp_attack',y,[]
    y=x.copy();k=np.arange(-20,21);y[p+k,1]+=.5*np.exp(-.5*(k/1.1)**2)
    yield 'clean_short_pulse',y,[]
    for ms in (.2,2.,10.):
        y=x.copy();q=p+round(sr*ms/1000);y[p,0]+=.5;y[q,0]-=.4
        yield f'pair_{ms}ms',y,[(p,0),(q,0)]
    y=x.copy();y[p,0]+=.45;y[p,1]-=.4
    yield 'stereo_coincident',y,[(p,0),(p,1)]


def run():
    totals={};cases=0
    with tempfile.TemporaryDirectory() as root:
        for dataset, make in [('prior',fixtures),('new',new_fixtures)]:
            for sr in (44100,48000):
                for name,x,truth in make(sr):
                    before=x.tobytes()
                    for mode in (0,128000,256000):
                        y,_,_=roundtrip(x,sr,mode,root) if mode else (x,0,0)
                        raw=enumerate_events(y,sr)
                        for gap in (0,.25,1.,5.):
                            g=clusters(raw,sr,gap) if gap else [(p,p,c,p,1) for p,c,v in raw]
                            assert sum(z[-1] for z in g)==len(raw)
                            key=(dataset,mode,gap);totals.setdefault(key,np.zeros(6,dtype=int));totals[key]+=score(g,truth,1)
                        cases+=1
                    assert before==x.tobytes()
    print('cases',cases,'truth/groups/covered/resolved/unmatched/merged')
    for key,v in totals.items():print(key,v.tolist())

if __name__=='__main__':run()
