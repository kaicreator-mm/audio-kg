"""Synthetic development benchmark, not a real-song or independent quality verdict."""
import argparse, collections, json, math, time
import numpy as np
import librosa
from acoustic import SR
from features import HOP,NAMES
T=[];LABEL=[]
for root in range(12):
    for kind,third in [('maj',4),('min',3)]:
        v=np.zeros(12);v[[root,(root+third)%12,(root+7)%12]]=1
        T.append(v/np.linalg.norm(v));LABEL.append(NAMES[root]+':'+kind)
T=np.array(T)
METHODS=('stft_mix_fixed','cqt_mix_fixed','hpss_cqt_mix_fixed','cqt_oracle_accomp_fixed','stft_mix_beat_estimated','cqt_mix_beat_estimated','hpss_cqt_mix_beat_estimated','cqt_oracle_accomp_beat_oracle')
def tone(m,t):return np.sin(2*np.pi*440*2**((m-69)/12)*t)
def fixtures():
    rng=np.random.default_rng(203)
    # All 24 triads appear in 6 four-chord tracks. Distinct known accompaniment,
    # distractor melody and percussion; nonaligned chord transitions.
    for i in range(6):
        accomp=[];voc=[];drum=[];ref=[];beats=[];pos=0
        for j in range(4):
            k=i*4+j;root=k//2;third=4 if k%2==0 else 3
            beatlen=(.40,.50,.60,.75)[(i+j)%4];n=round(3*beatlen*SR)
            t=np.arange(n)/SR
            mids=[48+root,48+root+third,48+root+7]
            # Alternate inversions and timbre; amplitude imbalance varies.
            mids[(i+j)%3]+=12
            y=sum(a*(tone(m,t)+.21*tone(m+12,t)) for a,m in zip((.08,.13,.06),mids))
            envelope=np.minimum(np.minimum(t/.025,(n/SR-t)/.025),1).clip(0,1)
            y*=envelope
            v=.14*tone(72+(root+2+(j%2)*3)%12,t)*(.75+.25*np.sin(2*np.pi*5*t))
            d=np.zeros(n)
            for b in range(3):
                start=round(b*beatlen*SR);z=min(n-start,1000);d[start:start+z]=.22*rng.normal(size=z)*np.exp(-np.arange(z)/160)
                beats.append((pos+start)/SR)
            accomp.append(y);voc.append(v);drum.append(d)
            ref.append((pos/SR,(pos+n)/SR,LABEL[k]));pos+=n
        a=np.concatenate(accomp).astype(np.float32);mix=(a+np.concatenate(voc)+np.concatenate(drum)).astype(np.float32)
        yield mix,a,ref,beats
    t=np.arange(SR*5)/SR
    for name,y in [('silence',np.zeros(len(t))),('percussion',.1*rng.normal(size=len(t))),('monophonic',.12*tone(60,t)),('diminished',sum(.08*tone(m,t) for m in (48,51,54))),('augmented',sum(.08*tone(m,t) for m in (48,52,56)))]:
        x=y.astype(np.float32);yield x,x,[(0,len(t)/SR,None)],list(np.arange(0,5,.5))
def estimate(y,method,beats):
    duration=len(y)/SR
    if np.sqrt(np.mean(y*y))<1e-5:return [(0,duration,None)]
    if method.startswith('stft'):
        S=np.abs(librosa.stft(y,n_fft=2048,hop_length=HOP));c=librosa.feature.chroma_stft(S=S**2,sr=SR,hop_length=HOP)
    else:
        z=librosa.effects.harmonic(y,margin=3) if method.startswith('hpss') else y
        c=librosa.feature.chroma_cqt(y=z,sr=SR,hop_length=HOP)
    if method.endswith('beat_estimated'):
        _,b=librosa.beat.beat_track(y=y,sr=SR,hop_length=HOP)
        times=librosa.frames_to_time(b,sr=SR,hop_length=HOP)
        # Estimated beat boundaries; one beat per window, no assumed meter.
        bounds=[0.]+[float(t) for t in times if 0<t<duration]+[duration]
    elif method.endswith('beat_oracle'):
        bounds=[0.]+[float(t) for t in beats if 0<t<duration]+[duration]
    else:
        block=max(1,round(2*SR/HOP));bounds=[i*HOP/SR for i in range(0,c.shape[1],block) if i*HOP/SR<duration]+[duration]
    out=[]
    for a,b in zip(bounds,bounds[1:]):
        idx=np.flatnonzero((np.arange(c.shape[1])*HOP/SR>=a)&(np.arange(c.shape[1])*HOP/SR<b))
        if not len(idx):out.append((a,b,None));continue
        v=c[:,idx].mean(axis=1);norm=np.linalg.norm(v);score=T@v/norm if norm>1e-8 else np.zeros(24)
        k,j=np.argsort(score)[-2:][::-1]
        out.append((a,b,LABEL[k] if score[k]>=.65 and score[k]-score[j]>=.035 else None))
    return out
def label_at(rows,t):
    return next((label for a,b,label in rows if a<=t<b),None)
def score(ref,pred,dur):
    c=collections.Counter()
    # Common 100-ms time samples across all methods, not unequal window counts.
    for t in np.arange(.05,dur,.1):
        truth=label_at(ref,t);guess=label_at(pred,t)
        if truth is None:c['negative_false_label' if guess is not None else 'negative_abstention']+=1
        else:c['triad_abstained' if guess is None else 'triad_correct' if guess==truth else 'triad_wrong']+=1
    return c
def main():
    reports={m:collections.Counter() for m in METHODS};elapsed={m:0. for m in METHODS}
    for mix,accomp,ref,beats in fixtures():
        for m in METHODS:
            start=time.monotonic();pred=estimate(accomp if 'oracle_accomp' in m else mix,m,beats)
            elapsed[m]+=time.monotonic()-start;reports[m].update(score(ref,pred,len(mix)/SR))
    out={}
    for m,c in reports.items():
        n=sum(c[k] for k in ('triad_correct','triad_wrong','triad_abstained'));neg=c['negative_false_label']+c['negative_abstention']
        out[m]={'counts':dict(c),'triad_accuracy':c['triad_correct']/n,'triad_coverage':(c['triad_correct']+c['triad_wrong'])/n,'negative_false_label_rate':c['negative_false_label']/neg,'elapsed_s':round(elapsed[m],3)}
    print(json.dumps({'scope':'SYNTHETIC_DEVELOPMENT_ONLY','methods':out,'acceptedClaims':0,'oracle_stems_and_beats_not_deployable':True},sort_keys=True))
if __name__=='__main__':main()
