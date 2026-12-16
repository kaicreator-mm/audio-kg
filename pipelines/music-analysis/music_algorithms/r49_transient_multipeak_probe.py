"""Candidate enumeration probe; not a defect classifier or edit permission."""
import numpy as np
from r49_transient_boundary_probe import challenge
from r49_transient_fixture_probe import isolated


def enumerate_events(x,sr):
    out=[]
    for a in range(0,len(x),sr):
        b=min(len(x),a+sr); start=max(0,a-2)
        v=np.abs(np.diff(x[start:b].astype(np.float64),n=2,axis=0))
        for ch in (0,1):
            q=v[:,ch]; med=float(np.median(q)); mad=float(np.median(np.abs(q-med)))
            eligible=np.flatnonzero((q>=.15)&((q-med)/max(1.4826*mad,1e-5)>=20))
            if not len(eligible):continue
            for group in np.split(eligible,np.flatnonzero(np.diff(eligible)>1)+1):
                k=int(group[np.argmax(q[group])]);out.append((start+k+1,ch,float(q[k])))
    return out


def run():
    total=np.zeros((2,3),dtype=int)
    for sr in (44100,48000):
        for label,x,truth in challenge(sr):
            raw=enumerate_events(x,sr)
            filt=[z for z in raw if isolated(x,sr,z[0],z[1])[0]]
            row=[]
            for i,got in enumerate((raw,filt)):
                hit=sum(any(abs(p-q)<=1 and c==d for q,d,*_ in got) for p,c in truth)
                fp=sum(not any(abs(p-q)<=1 and c==d for p,c in truth) for q,d,*_ in got)
                total[i]+=(len(truth),hit,fp);row.append((hit,fp))
            print(sr,label,len(truth),row)
    print('truth,hit,unmatched candidates',total.tolist())

if __name__=='__main__':run()
