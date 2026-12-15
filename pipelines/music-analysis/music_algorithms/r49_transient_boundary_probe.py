"""Independent synthetic challenge; no real audio or repair authority."""
import numpy as np
from r49_transient_fixture_probe import events, isolated


def challenge(sr):
    t=np.arange(2*sr)/sr
    bed=.07*np.sin(2*np.pi*137*t)+.04*np.sin(2*np.pi*763*t)
    x=np.column_stack((bed,.9*bed)).astype('<f4')
    p=sr//2
    for label, width in [('clean_short_pulse', 1.2), ('clean_smooth_attack', 6.)]:
        y=x.copy(); k=np.arange(-32,33); y[p+k,0]+=.55*np.exp(-.5*(k/width)**2)
        yield label,y,[]
    y=x.copy(); y[p,0]+=.4; y[p+sr//4,0]-=.3
    yield 'two_clicks_same_window',y,[(p,0),(p+sr//4,0)]
    y=x.copy(); y[p,0]+=.36; y[p+4,0]-=.32
    yield 'neighbor_clicks',y,[(p,0),(p+4,0)]
    y=x.copy(); k=np.arange(-6,7); y[p+k,0]+=.45*np.sinc(k/2.5)*np.hanning(13)
    yield 'smeared_click_surrogate_not_codec',y,[(p,0)]
    y=x*.01; y[p,0]+=.04
    yield 'quiet_click',y,[(p,0)]
    y=x.copy(); y[1,0]+=.4
    yield 'edge_click',y,[(1,0)]


def run():
    total=np.zeros((2,3),dtype=int)
    for sr in (44100,48000):
        for label,x,truth in challenge(sr):
            orig=x.tobytes(); raw=events(x,sr)
            filt=[z for z in raw if isolated(x,sr,z[0],z[1])[0]]
            row=[]
            for i,got in enumerate((raw,filt)):
                hit=sum(any(abs(p-q)<=1 and c==d for q,d,*_ in got) for p,c in truth)
                fp=sum(not any(abs(p-q)<=1 and c==d for p,c in truth) for q,d,*_ in got)
                total[i]+=(len(truth),hit,fp); row.append((hit,fp))
            assert x.tobytes()==orig
            print(sr,label,len(truth),row)
    print('truth,hit,unmatched candidates',total.tolist())
    return total

if __name__=='__main__':run()
