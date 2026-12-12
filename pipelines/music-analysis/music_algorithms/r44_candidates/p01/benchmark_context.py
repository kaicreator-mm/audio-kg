"""Frozen source-free examples; declared F0 and target truth are synthetic."""
import json,time,sys,resource
from pathlib import Path
import numpy as np,scipy
from scipy import fft
from context_notes import Span,infer,render

def hz(m): return 440*2**((m-69)/12)
def setup(m):
    spans=[Span(i*24000,(i+1)*24000,hz(v),1.) for i,v in enumerate(m)]
    x=np.concatenate([(0.2*np.sin(2*np.pi*hz(v)*np.arange(24000)/48000)).astype(np.float32) for v in m])
    return x,spans

def estimate(x):
    x=x[4800:-4800].astype(float); n=262144
    f=np.abs(fft.rfft(x*np.hanning(len(x)),n=n)); i=np.argmax(f[1:])+1
    a,b,c=np.log(np.maximum(f[i-1:i+2],1e-30)); k=i+.5*(a-c)/(a-2*b+c)
    return 69+12*np.log2(k*48000/n/440)

def main():
    cases=[('jitter',[60.05,60.48,60.52,60.45,60.05],[60]*5),('step',[60.1,60.2,61.8,62.1,62.2],[60,60,62,62,62]),('passing_note_negative',[60.05,60.05,60.65,60.05,60.05],[60,60,61,60,60])]
    rows=[]
    for name,m,truth in cases:
        x,s=setup(m); row={'case':name,'truth':truth,'input_midi':m,'routes':{}}
        for label,p in [('nearest',0),('context',.8)]:
            t=time.perf_counter(); r=render(x,s,[60,61,62],transition_penalty=p); elapsed=time.perf_counter()-t
            estimated=[estimate(r.audio[v.start:v.end]) for v in s]
            row['routes'][label]={'notes':r.notes,'correct_notes':sum(a==b for a,b in zip(r.notes,truth)),'switches':sum(a!=b for a,b in zip(r.notes,r.notes[1:])),'status':r.status,'frames':len(r.audio),'estimated_midi':estimated,'max_error_to_inferred_cents':max(abs(a-b)*100 for a,b in zip(estimated,r.notes)),'max_error_to_truth_cents':max(abs(a-b)*100 for a,b in zip(estimated,truth)),'seconds':elapsed}
        rows.append(row)
    x,s=setup([60.4]*20); timings=[]
    for _ in range(5):
        t=time.perf_counter(); r=render(x,s,[60,61]); timings.append(time.perf_counter()-t); assert r.status=='RENDERED'
    result={'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'scipy':scipy.__version__},'cases':rows,'ten_second_median_seconds':float(np.median(timings)),'process_peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'synthetic declared F0 and note truth; not natural pitch estimation or perceptual evaluation'}
    Path(__file__).with_name('CONTEXT-EVIDENCE.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
if __name__=='__main__': main()
