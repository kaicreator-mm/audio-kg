"""Defect-focused synthetic stress for chord candidates (#207 R9).

Targets the weaknesses recorded in R3/R6: strong melody interference, melody
in the accompaniment register, detuning, complex (non-triad) harmony, unstable
chord boundaries and bass/inversion ambiguity. Synthetic development fixture
with exact millisecond accounting; not real-song accuracy, no threshold
adoption, no cultural inference. Real estimated stems need GPU admission and
independent references (still absent).
"""
import collections,json
import numpy as np
import librosa
from harmony_benchmark import LABEL,T,SR,HOP
from paired_contracts import chord_time
INTERVALS={'maj':[0,4,7],'min':[0,3,7],'maj7':[0,4,7,11],'min7':[0,3,7,10],'dom7':[0,4,7,10],'sus2':[0,2,7],'sus4':[0,5,7],'dim':[0,3,6],'aug':[0,4,8]}
MINOR={'min','min7','dim'}
METHODS=('stft_fixed','cqt_fixed','cqt_tuning_fixed','cqt_tuning_beat_est','cqt_tuning_beat_oracle','hpss_tuning_beat_est','blend_tuning_beat_est','bass_tuning_beat_est','hpss_bass_tuning_beat_est')
def tone(m,t):return np.sin(2*np.pi*440*2**((m-69)/12)*t)+.21*np.sin(2*np.pi*440*2**((m+12-69)/12)*t)
def fixture(seed,chord='maj',seconds=2.0,cents=0,lead=67,level=.2,chordal=False,bass='root',fade_ms=20):
    rng=np.random.default_rng(seed);parts=[];ref=[];beats=[];pos=0
    for j,k in enumerate((0,5,9,2,7,11,4)):
        n=round(SR*seconds);t=np.arange(n)/SR;iv=INTERVALS[chord];third=3 if chord in MINOR else 4
        notes=[48+k+i for i in iv];amps=[.08,.13,.06,.05][:len(iv)]
        low={'root':36+k,'third':36+k+third,'fifth':36+k+7}[bass];notes=[m-12 if m==48+k else m for m in notes]+[low];amps=amps+[.16]
        y=sum(a*tone(m+cents/100,t) for a,m in zip(amps,notes))
        steps=7;seg=n//steps
        for s in range(steps):
            # Chordal melody repeats chord tones in the lead register; otherwise stepwise non-chord tones.
            note=(lead+k+iv[s%len(iv)]) if chordal else (lead+(k+(2*s+j))%12-6)
            x=t[s*seg:(s+1)*seg];y[s*seg:(s+1)*seg]+=level*tone(note+cents/100,x)*(.75+.25*np.sin(2*np.pi*5*x))
        for b in range(max(1,round(seconds/.5))):
            off=round(b*.5*SR);z=min(n-off,700);y[off:off+z]+=.12*rng.normal(size=z)*np.exp(-np.arange(z)/100);beats.append((pos+off)/SR)
        f=max(1,round(SR*fade_ms/1000));env=np.minimum(np.minimum(t*SR/f,(n/SR-t)*SR/f),1).clip(0,1);y*=env
        parts.append(y.astype(np.float32));ref.append((pos/SR,(pos+n)/SR,LABEL[2*k] if chord=='maj' else LABEL[2*k+1] if chord=='min' else None,'TRIAD' if chord in ('maj','min') else 'OUTSIDE_VOCAB'));pos+=n
    return np.concatenate(parts),ref,beats
def unit(v):
    n=np.linalg.norm(v);return v/n if n>1e-8 else np.zeros(12)
def chromas(y):
    tuning=float(librosa.estimate_tuning(y=y,sr=SR))
    S=np.abs(librosa.stft(y,n_fft=2048,hop_length=HOP));stft=librosa.feature.chroma_stft(S=S**2,sr=SR,hop_length=HOP)
    cqt=lambda z,**kw:librosa.feature.chroma_cqt(y=z,sr=SR,hop_length=HOP,**kw)
    c0=cqt(y,tuning=0.0);ct=cqt(y,tuning=tuning);low=cqt(y,tuning=tuning,fmin=librosa.note_to_hz('C2'),n_octaves=3);bass=cqt(y,tuning=tuning,fmin=librosa.note_to_hz('C1'),n_octaves=2)
    h=librosa.effects.harmonic(y,margin=3);ch=cqt(h,tuning=tuning);bh=cqt(h,tuning=tuning,fmin=librosa.note_to_hz('C1'),n_octaves=2)
    return {'stft_fixed':stft,'cqt_fixed':c0,'cqt_tuning_fixed':ct,'hpss_tuning_beat_est':ch,'blend_tuning_beat_est':ct+low,'bass_tuning_beat_est':None,'hpss_bass_tuning_beat_est':None},(ct,low,bass,ch,bh)
def estimate(y,method,beats,cache=None):
    d=len(y)/SR
    if np.sqrt(np.mean(y*y))<1e-5:return [(0,d,None)]
    base,(ct,low,bass,ch,bh)=cache if cache is not None else chromas(y)
    if method=='bass_tuning_beat_est':c=ct/np.maximum(np.linalg.norm(ct,axis=0),1e-8)+.5*bass/np.maximum(np.linalg.norm(bass,axis=0),1e-8)
    elif method=='hpss_bass_tuning_beat_est':c=ch/np.maximum(np.linalg.norm(ch,axis=0),1e-8)+.5*bh/np.maximum(np.linalg.norm(bh,axis=0),1e-8)
    elif method=='blend_tuning_beat_est':c=ct+low
    else:c=base[method]
    if method.endswith('beat_est'):
        _,b=librosa.beat.beat_track(y=y,sr=SR,hop_length=HOP);times=librosa.frames_to_time(b,sr=SR,hop_length=HOP);bounds=[0.]+[float(x) for x in times if 0<x<d]+[d]
    elif method.endswith('beat_oracle'):bounds=[0.]+[float(x) for x in beats if 0<x<d]+[d]
    else:
        block=max(1,round(2*SR/HOP));bounds=[i*HOP/SR for i in range(0,c.shape[1],block) if i*HOP/SR<d]+[d]
    frames=np.arange(c.shape[1])*HOP/SR;out=[]
    for a,b in zip(bounds,bounds[1:]):
        idx=np.flatnonzero((frames>=a)&(frames<b))
        if not len(idx):out.append((a,b,None));continue
        v=unit(c[:,idx].mean(axis=1));score=T@v;k,j=np.argsort(score)[-2:][::-1]
        out.append((a,b,LABEL[k] if score[k]>=.65 and score[k]-score[j]>=.035 else None))
    return out
def ref_rows(ref,duration):
    out=[];last=0
    for i,(a,b,l,st) in enumerate(ref):
        end=duration if i==len(ref)-1 else round(b*1000)
        if end<=last:continue
        out.append({'start_ms':last,'end_ms':end,'label':l,'state':st});last=end
    assert last==duration;return out
def pred_rows(seq,duration):
    out=[];last=0
    for i,(a,b,l) in enumerate(seq):
        end=duration if i==len(seq)-1 else round(b*1000)
        if end<=last:continue
        out.append({'start_ms':last,'end_ms':end,'label':l});last=end
    assert last==duration;return out
def cases():
    for i,lead in enumerate((84,72,67,60)):yield 'melody_register',f'lead-{lead}',fixture(900+i,lead=lead,level=.25)
    for i,lev in enumerate((.2,.35,.5)):yield 'melody_strength',f'level-{lev}',fixture(910+i,lead=67,level=lev)
    yield 'melody_chordal','chordal-67',fixture(920,lead=67,level=.3,chordal=True)
    for i,c in enumerate((-40,-25,25,40)):yield 'detune',f'cents-{c}',fixture(930+i,cents=c,lead=67,level=.2)
    for i,ch in enumerate(('maj','min','maj7','min7','dom7','sus2','sus4','dim','aug')):yield 'complex',ch,fixture(940+i,chord=ch,lead=67,level=.12)
    for i,s in enumerate((.25,.5,1.,2.,4.)):yield 'boundary',f'sec-{s}',fixture(950+i,seconds=s,lead=72,level=.12)
    for i,s in enumerate((.25,.5,1.)):yield 'boundary_legato',f'sec-{s}',fixture(960+i,seconds=s,lead=72,level=.12,fade_ms=150)
    for i,b in enumerate(('root','third','fifth')):yield 'inversion',f'bass-{b}',fixture(970+i,bass=b,lead=84,level=.1)
    for i,ch in enumerate(('maj','min')):yield 'inversion_strong_bass',ch,fixture(980+i,chord=ch,bass='fifth',lead=84,level=.1)
def main():
    fam=collections.defaultdict(lambda:collections.defaultdict(collections.Counter));case_rows=[]
    for family,name,(y,ref,beats) in cases():
        d=round(len(y)/SR*1000);truth=ref_rows(ref,d);row={'family':family,'case':name,'duration_ms':d,'methods':{}};cache=chromas(y) if np.sqrt(np.mean(y*y))>=1e-5 else None
        for m in METHODS:
            c=chord_time(truth,pred_rows(estimate(y,m,beats,cache),d),d,LABEL);row['methods'][m]=c;fam[family][m].update(c)
        case_rows.append(row);print(json.dumps({'case':family+'/'+name,'done':True}),flush=True)
    print(json.dumps({'status':'SYNTHETIC_DEFECT_STRESS_ONLY','scope':'development fixture; not real-song accuracy; no threshold adoption','methods':list(METHODS),'families':{f:{m:dict(c) for m,c in v.items()} for f,v in fam.items()},'cases':case_rows,'acceptedClaims':0},sort_keys=True))
if __name__=='__main__':main()
