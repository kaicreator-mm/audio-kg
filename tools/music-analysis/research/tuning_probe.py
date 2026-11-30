"""Synthetic development comparison, including tuning and bass-feature ablation."""
import collections,json,time
import numpy as np
import librosa
from harmony_stress import fixture,rows
from harmony_benchmark import fixtures,estimate,LABEL,T,SR,HOP
from paired_contracts import chord_time

def candidate(y,mode):
    duration=len(y)/SR
    if np.sqrt(np.mean(y*y))<1e-5:return [(0,duration,None)],0.
    tuning=float(librosa.estimate_tuning(y=y,sr=SR)) if mode!='fixed_tuning' else 0.
    c=librosa.feature.chroma_cqt(y=y,sr=SR,hop_length=HOP,tuning=tuning)
    low=None
    if mode=='estimated_tuning_bass':
        low=librosa.feature.chroma_cqt(y=y,sr=SR,hop_length=HOP,tuning=tuning,fmin=librosa.note_to_hz('C2'),n_octaves=2)
    _,beat=librosa.beat.beat_track(y=y,sr=SR,hop_length=HOP)
    bounds=[0.]+[float(t) for t in librosa.frames_to_time(beat,sr=SR,hop_length=HOP) if 0<t<duration]+[duration]
    times=np.arange(c.shape[1])*HOP/SR
    out=[]
    for a,b in zip(bounds,bounds[1:]):
        idx=np.flatnonzero((times>=a)&(times<b))
        if not len(idx):out.append((a,b,None));continue
        v=c[:,idx].mean(axis=1);norm=np.linalg.norm(v)
        score=T@v/norm if norm>1e-8 else np.zeros(24)
        # Bass is only a small tie-breaking feature, not a root constraint:
        # inversions can have non-root bass. Keep the original score gate.
        rank=score.copy()
        if low is not None:
            z=low[:,idx[idx<low.shape[1]]]
            if z.size:
                bass=z.mean(axis=1);bn=np.linalg.norm(bass)
                if bn>1e-8:rank+=.05*(T@bass/bn)
        k,j=np.argsort(rank)[-2:][::-1]
        out.append((a,b,LABEL[k] if score[k]>=.65 and rank[k]-rank[j]>=.035 else None))
    return out,tuning

def main():
    cases=[];totals=collections.defaultdict(collections.Counter)
    data=[(f'stress-{i}',*fixture(c,t,l,400+i),c) for i,(c,t,l) in enumerate(((0,.5,.08),(25,.5,.08),(-25,.5,.08),(0,.32,.08),(0,.75,.08),(0,.5,.22)))]
    # Retain original synthetic negatives as a separate control group.
    for i,(mix,accomp,ref,beats) in enumerate(fixtures()):
        if ref[0][2] is None:data.append((f'negative-{i}',mix,ref,beats,None))
    for name,y,ref,beats,cents in data:
        d=round(len(y)/SR*1000);truth=rows(ref,d,True);result={}
        for mode in ('original_cqt','fixed_tuning','estimated_tuning','estimated_tuning_bass'):
            if mode=='original_cqt':pred=estimate(y,'cqt_mix_beat_estimated',beats);tuning=None
            else:pred,tuning=candidate(y,mode)
            counts=chord_time(truth,rows(pred,d,False),d,LABEL)
            totals[mode].update(counts);result[mode]={'counts':counts,'estimated_cents':None if tuning is None else round(tuning*100,2)}
        cases.append({'fixture':name,'known_offset_cents':cents,'duration_ms':d,'variants':result})
    print(json.dumps({'status':'SYNTHETIC_DEVELOPMENT_ONLY','cases':cases,'totals':{k:dict(v) for k,v in totals.items()},'acceptedClaims':0},sort_keys=True))
if __name__=='__main__':main()
