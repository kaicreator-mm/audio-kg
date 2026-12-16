"""Actual AAC roundtrip of synthetic signals; observation only, not repair authority."""
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from r49_transient_multipeak_probe import enumerate_events
from r49_transient_fixture_probe import isolated


def fixtures(sr):
    t=np.arange(2*sr)/sr
    # Rich harmonic bed and shaped percussion (not a song/recording).
    b=.10*np.sin(2*np.pi*173*t)+.05*np.sin(2*np.pi*819*t)+.025*np.sin(2*np.pi*2701*t)
    x=np.column_stack((b,.8*b)).astype('<f4')
    p=sr//2; q=sr+sr//3
    yield 'clean_bed',x,[]
    y=x.copy(); u=np.arange(int(.07*sr))/sr
    y[p:p+len(u),0]+=.5*np.exp(-80*u)*np.sin(2*np.pi*7800*u)
    yield 'clean_percussion',y,[]
    y=x.copy(); k=np.arange(-32,33); y[p+k,0]+=.45*np.exp(-.5*(k/1.3)**2)
    yield 'clean_short_pulse',y,[]
    y=x.copy(); y[p,0]+=.5; y[q,1]-=.4
    yield 'isolated_clicks',y,[(p,0),(q,1)]
    y=x.copy(); y[p,0]+=.4; y[p+6,0]-=.35
    yield 'adjacent_clicks',y,[(p,0),(p+6,0)]
    y=x*.03; y[q,0]+=.05
    yield 'quiet_click',y,[(q,0)]


def ff(args, data=None):
    return subprocess.run(['ffmpeg','-v','error','-nostdin','-y',*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout


def roundtrip(x,sr,bitrate,root):
    dest=Path(root)/'probe.m4a'
    ff(['-f','f32le','-ar',str(sr),'-ac','2','-i','pipe:0','-c:a','aac','-b:a',str(bitrate),'-threads','1',str(dest)],x.tobytes())
    raw=ff(['-i',str(dest),'-c:a','pcm_f32le','-f','f32le','pipe:1'])
    y=np.frombuffer(raw,dtype='<f4').reshape(-1,2)
    if len(y)<len(x) or not np.isfinite(y).all():raise ValueError('decode geometry')
    # AAC trailing padding is not an event; compare only original frame extent.
    # Verify time origin against the unchanged harmonic bed, before any event.
    a=sr//10; n=sr//5; ref=x[a:a+n,0].astype(np.float64)
    offsets=range(-64,65)
    lag=max(offsets,key=lambda k:float(ref @ y[a+k:a+k+n,0].astype(np.float64)))
    if abs(lag)>1:raise ValueError(f'uncertain time origin {lag}')
    return y[:len(x)],len(y)-len(x),lag


def stats(got,truth,tol):
    return (sum(any(abs(p-q)<=tol and c==d for q,d,*_ in got) for p,c in truth),sum(not any(abs(p-q)<=tol and c==d for p,c in truth) for q,d,*_ in got))


def run():
    totals={}; count=0
    print(subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0], 'numpy',np.__version__)
    with tempfile.TemporaryDirectory() as root:
        for sr in (44100,48000):
            for label,x,truth in fixtures(sr):
                before=x.tobytes()
                for mode in (0,128000,256000):
                    y,pad,lag=roundtrip(x,sr,mode,root) if mode else (x,0,0)
                    raw=enumerate_events(y,sr)
                    iso=[z for z in raw if isolated(y,sr,z[0],z[1])[0]]
                    for name,got in [('raw',raw),('isolated',iso)]:
                        h1,f1=stats(got,truth,1); h5,f5=stats(got,truth,round(.005*sr))
                        key=(mode,name); totals.setdefault(key,np.zeros(5,dtype=int)); totals[key]+=(len(truth),h1,f1,h5,f5)
                    print(sr,label,mode,'pad',pad,'lag',lag,'raw',stats(raw,truth,1),stats(raw,truth,round(.005*sr)),'isolated',stats(iso,truth,1),stats(iso,truth,round(.005*sr)))
                    count+=1
                assert x.tobytes()==before
    print('cases',count,'truth/hit1/unmatched1/hit5ms/unmatched5ms')
    for key,value in totals.items():print(key,value.tolist())

if __name__=='__main__':run()
