"""Deterministic source-free matched baseline experiment."""
import json, time, platform, resource
from pathlib import Path
import numpy as np
import scipy
from anchored_pv import render, _pv

def run():
    rows=[]
    for stretch in (.85,1.1,1.2):
        for centers in ((36000,),(36000,96000)):
            x=np.zeros(144000,np.float32)
            for a in centers: x[a]=.7
            t=time.perf_counter(); b=_pv.phase_vocoder(x,stretch); bt=time.perf_counter()-t
            t=time.perf_counter(); r=render(x,stretch,list(centers)); rt=time.perf_counter()-t
            assert b.status==r.status=='RENDERED'
            events=[]
            for a,z in zip(centers,r.anchors):
                radius=1500
                def measure(y):
                    k=int(np.argmax(np.abs(y[z-radius:z+radius+1])))+z-radius
                    return dict(offset_frames=k-z,peak=float(abs(y[k])),core_error=float(np.max(np.abs(y[z-480:z+481]-x[a-480:a+481]))))
                events.append(dict(source=a,target=z,baseline=measure(b.audio),candidate=measure(r.audio)))
            rows.append(dict(stretch=stretch,events=events,baseline_s=bt,candidate_s=rt,frames=len(r.audio)))
    # Tone-only control checks adjacent gaps and seam cost; not a natural listening test.
    t=np.arange(144000)/48000; x=(.15*np.sin(2*np.pi*220*t)).astype(np.float32)
    b=_pv.phase_vocoder(x,1.1); r=render(x,1.1,[36000,96000]); assert r.status=='RENDERED'
    def freq(y):
        s=y[5000:30000].astype(float); n=262144; z=np.abs(np.fft.rfft(s*np.hanning(len(s)),n)); return float(np.argmax(z)*48000/n)
    seam=[]
    for a in r.anchors:
        # A core's outer seam can be exact while phase blending creates artifacts nearby.
        local=r.audio[a-720:a+721]; seam.append(float(np.max(np.abs(np.diff(local)))))
    mixed=[]
    for stretch in (.85,1.1,1.2):
        y=x.copy()
        for a in (36000,96000): y[a]+=.6
        b=_pv.phase_vocoder(y,stretch); r=render(y,stretch,[36000,96000]); assert b.status==r.status=='RENDERED'
        mixed.append(dict(stretch=stretch,core_max_errors=[float(np.max(np.abs(r.audio[z-480:z+481]-y[a-480:a+481]))) for a,z in zip((36000,96000),r.anchors)],baseline_hz=freq(b.audio),candidate_hz=freq(r.audio)))
    result=dict(mixed=mixed,scope='synthetic only, explicit known anchors; no detection or quality qualification',runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),rows=rows,tone=dict(baseline_hz=freq(b.audio),candidate_hz=freq(r.audio),candidate_seam_max_sample_step=seam,input_max_sample_step=float(np.max(np.abs(np.diff(x))))),negative=dict(extreme_ratio=render(x,1.25,[36000]).reason,close_anchor=render(x,1.1,[3000]).reason),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    Path(__file__).with_name('evidence.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__': run()
