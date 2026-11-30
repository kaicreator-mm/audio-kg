"""Synthetic development ablation: register-restricted chroma, not a stem separator."""
import collections,json
import numpy as np
import librosa
from harmony_benchmark import LABEL,T,SR,HOP,tone,fixtures
from harmony_stress import rows
from paired_contracts import chord_time
def fixture(seed,lead_register,level,overtones):
    rng=np.random.default_rng(seed);parts=[];ref=[];pos=0
    for j,k in enumerate((0,15,8,23,4,19)):
        n=round(SR*.5*(2+j%3));t=np.arange(n)/SR
        root=k//2;third=4 if k%2==0 else 3
        notes=[48+root,48+root+third,48+root+7];notes[j%3]+=12
        y=sum(a*(tone(m,t)+overtones*tone(m+12,t)) for a,m in zip((.1,.07,.05),notes))
        y+=level*tone(lead_register+(root+1+j)%12,t)
        for beat in range(2+j%3):
            off=round(beat*.5*SR);z=min(n-off,700);y[off:off+z]+=.12*rng.normal(size=z)*np.exp(-np.arange(z)/100)
        parts.append(y.astype(np.float32));ref.append((pos/SR,(pos+n)/SR,LABEL[k]));pos+=n
    return np.concatenate(parts),ref
def estimate(y):
    d=len(y)/SR;names=('full','low_three_octaves','equal_blend')
    if np.sqrt(np.mean(y*y))<1e-5:return {m:[(0,d,None)] for m in names}
    tuning=float(librosa.estimate_tuning(y=y,sr=SR))
    full=librosa.feature.chroma_cqt(y=y,sr=SR,hop_length=HOP,tuning=tuning)
    low=librosa.feature.chroma_cqt(y=y,sr=SR,hop_length=HOP,tuning=tuning,fmin=librosa.note_to_hz('C2'),n_octaves=3)
    _,beat=librosa.beat.beat_track(y=y,sr=SR,hop_length=HOP)
    bounds=[0.]+[float(t) for t in librosa.frames_to_time(beat,sr=SR,hop_length=HOP) if 0<t<d]+[d]
    times=np.arange(min(full.shape[1],low.shape[1]))*HOP/SR
    out={m:[] for m in names}
    for a,b in zip(bounds,bounds[1:]):
        ix=np.flatnonzero((times>=a)&(times<b))
        if not len(ix):
            for m in names:out[m].append((a,b,None))
            continue
        def unit(v):
            n=np.linalg.norm(v);return v/n if n>1e-8 else np.zeros(12)
        f=unit(full[:,ix].mean(axis=1));l=unit(low[:,ix].mean(axis=1))
        for m,v in zip(names,(f,l,unit(f+l))):
            score=T@v;k,j=np.argsort(score)[-2:][::-1]
            out[m].append((a,b,LABEL[k] if score[k]>=.65 and score[k]-score[j]>=.035 else None))
    return out
def main():
    data=[]
    for i,(reg,lev,harm) in enumerate(((84,.22,0),(72,.22,0),(60,.22,0),(84,.22,.5),(60,.22,.5),(84,.08,.5))):
        y,ref=fixture(600+i,reg,lev,harm);data.append((f'register-{reg}-level-{lev}-harm-{harm}',y,ref))
    for i,(mix,accomp,ref,beats) in enumerate(fixtures()):
        if ref[0][2] is None:data.append((f'negative-{i}',mix,ref))
    cases=[];totals=collections.defaultdict(collections.Counter)
    for name,y,ref in data:
        d=round(len(y)/SR*1000);truth=rows(ref,d,True);counts={}
        for m,pred in estimate(y).items():
            c=chord_time(truth,rows(pred,d,False),d,LABEL);counts[m]=c;totals[m].update(c)
        cases.append({'fixture':name,'duration_ms':d,'variants':counts})
    print(json.dumps({'status':'SYNTHETIC_DEVELOPMENT_ONLY','cases':cases,'totals':{k:dict(v) for k,v in totals.items()},'acceptedClaims':0},sort_keys=True))
if __name__=='__main__':main()
