import numpy as np

def events(x, sr):
    result=[]
    for a in range(0,len(x),sr):
        b=min(len(x),a+sr); start=max(0,a-2)
        z=x[start:b].astype(np.float64)
        v=np.abs(np.diff(z,n=2,axis=0))
        for ch in (0,1):
            q=v[:,ch]; med=float(np.median(q)); mad=float(np.median(np.abs(q-med))); k=int(np.argmax(q)); value=float(q[k]); robust=(value-med)/max(1.4826*mad,1e-5)
            if value>=.15 and robust>=20:
                result.append((start+k+1,ch,value,robust))
    return result

def fixtures(sr):
    t=np.arange(sr*4)/sr
    # simple bass + harmonic bed, not a recording
    bed=.12*np.sin(2*np.pi*110*t)+.06*np.sin(2*np.pi*440*t)
    x=np.column_stack([bed, .8*bed]).astype('<f4')
    yield 'clean_bed',x,[]
    for name, stereo in [('clean_percussion_stereo',True),('clean_percussion_panned',False)]:
        y=x.copy(); p=sr+sr//2; u=np.arange(int(.08*sr))/sr
        # band-limited attack with rapidly decaying high partials
        hit=.65*np.exp(-u*95)*np.sin(2*np.pi*6500*u)+.16*np.exp(-u*35)*np.sin(2*np.pi*180*u)
        y[p:p+len(u),0]+=hit
        if stereo:y[p:p+len(u),1]+=.7*hit
        yield name,y,[]
    for name, stereo in [('injected_single_sample_mono',False),('injected_single_sample_stereo',True)]:
        y=x.copy(); p=sr*2+sr//3; y[p,0]+=.55; truth=[(p,0)]
        if stereo:y[p,1]-=.55;truth.append((p,1))
        yield name,y,truth
    y=x.copy(); p=sr*3; y[p,0]+=.4; yield 'injected_at_window_boundary',y,[(p,0)]

if __name__=='__main__':
    print('numpy',np.__version__)
    total=[0,0,0]
    for sr in (44100,48000):
        for name,x,truth in fixtures(sr):
            got=events(x,sr); hits=sum(any(abs(p-q)<=1 and c==d for q,d,*_ in got) for p,c in truth); fp=sum(not any(abs(p-q)<=1 and c==d for p,c in truth) for q,d,*_ in got)
            print(sr,name,'truth',len(truth),'hits',hits,'nontruth_candidates',fp,'events',[(p,c,round(v,4)) for p,c,v,_ in got]); total[0]+=len(truth);total[1]+=hits;total[2]+=fp
    print('TOTAL',total)

def isolated(x,sr,p,ch):
    # Outside the direct 3-sample influence, compare local attack energy.
    radius=max(8,round(.001*sr)); lo=max(0,p-radius); hi=min(len(x),p+radius+1)
    if p-lo<radius or hi-p-1<radius:return False,0.
    d=np.abs(np.diff(x[lo:hi,ch].astype(np.float64),n=2)); j=p-lo-1
    bg=np.concatenate((d[:j-1],d[j+2:])); ratio=float(d[j]/max(np.percentile(bg,90),1e-5))
    return ratio>=8,ratio

if __name__=='__main__':
    total=[0,0,0];
    for sr in (44100,48000):
        for name,x,truth in fixtures(sr):
            got=events(x,sr); keep=[]
            for p,ch,*_ in got:
                ok,ratio=isolated(x,sr,p,ch); print('isolation',sr,name,p,ch,round(ratio,2),ok)
                if ok:keep.append((p,ch))
            hits=sum(any(abs(p-q)<=1 and c==d for q,d in keep) for p,c in truth); fp=sum(not any(abs(p-q)<=1 and c==d for p,c in truth) for q,d in keep);total[0]+=len(truth);total[1]+=hits;total[2]+=fp
    print('EXPLORATORY_ISOLATION_TOTAL',total)
