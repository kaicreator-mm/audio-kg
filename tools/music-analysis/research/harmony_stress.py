"""Additional synthetic stress, exact time accounting, no real-song claims."""
import collections,json,numpy as np,librosa
from harmony_benchmark import estimate,LABEL,SR,tone
from paired_contracts import chord_time
def fixture(cents,tempo,level,seed):
    rng=np.random.default_rng(seed);mix=[];ref=[];pos=0;beats=[]
    for j,k in enumerate((0,15,8,23,4,19)):
        n=round(SR*tempo*(2+j%3));t=np.arange(n)/SR;root=k//2;third=4 if k%2==0 else 3
        # Independent generator: pitch offset applied to all pitched sources.
        mids=[48+root,48+root+third,48+root+7];mids[j%3]+=12
        a=sum(v*tone(m+cents/100,t) for v,m in zip((.10,.07,.05),mids))
        a+=level*tone(72+(root+1+j)%12+cents/100,t)
        for b in range(2+j%3):
            off=round(b*tempo*SR);z=min(n-off,700);a[off:off+z]+=.12*rng.normal(size=z)*np.exp(-np.arange(z)/100);beats.append((pos+off)/SR)
        mix.append(a.astype(np.float32));ref.append((pos/SR,(pos+n)/SR,LABEL[k]));pos+=n
    return np.concatenate(mix),ref,beats
def rows(seq,duration,ref):
    out=[];last=0
    for i,(a,b,l) in enumerate(seq):
        end=duration if i==len(seq)-1 else round(b*1000)
        if end<=last:continue
        row={'start_ms':last,'end_ms':end,'label':l}
        if ref:row['state']='TRIAD' if l is not None else 'NO_CHORD'
        out.append(row);last=end
    assert last==duration
    return out
def main():
    results=[]
    for i,(cents,tempo,level) in enumerate(((0,.5,.08),(25,.5,.08),(-25,.5,.08),(0,.32,.08),(0,.75,.08),(0,.5,.22))):
        y,ref,beats=fixture(cents,tempo,level,400+i);d=round(len(y)/SR*1000);truth=rows(ref,d,True)
        variants={}
        for m in ('cqt_mix_fixed','cqt_mix_beat_estimated','hpss_cqt_mix_beat_estimated'):
            pred=rows(estimate(y,m,beats),d,False);c=chord_time(truth,pred,d,LABEL);variants[m]=c
        results.append({'cents':cents,'beat_seconds':tempo,'distractor_amplitude':level,'duration_ms':d,'variants':variants})
    print(json.dumps({'status':'SYNTHETIC_STRESS_ONLY','cases':results,'acceptedClaims':0},sort_keys=True))
if __name__=='__main__':main()
