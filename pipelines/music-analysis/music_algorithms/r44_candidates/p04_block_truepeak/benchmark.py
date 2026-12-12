import json, time, sys, resource
import numpy as np
import scipy
from block_truepeak import render,_meter,_upsample,CHUNK,BLOCK
from test_block_truepeak import tone

def db(x):return float(20*np.log10(max(x,1e-30)))
def main():
    rows=[]
    for f,ph in [(12000,np.pi/4),(16000,np.pi/2),(18000,np.pi/8)]:
        for ceiling in [-2,-4]:
            x=tone(f,.99,ph);r=render(x,ceiling)
            clipped=np.clip(x,-10**(ceiling/20),10**(ceiling/20))
            rows.append(dict(hz=f,phase=ph,ceiling=ceiling,input_sample=db(np.max(abs(x))),input_guard=db(r.input_peak),sample_clip_guard=db(_meter(clipped)),status=r.status,candidate_guard=db(r.candidate_peak),returned_guard=db(_meter(r.audio)),minimum_gain=r.minimum_gain))
    x=tone(440,.1);x[10000:11000]=tone(n=1000);r=render(x,-4)
    negative=dict(status=r.status,neighbor_db=db(np.linalg.norm(r.audio[9900:10000])/np.linalg.norm(x[9900:10000])),far_exact=bool(np.array_equal(x[20000:],r.audio[20000:])))
    x=tone(12000,.99,n=480000);timings={k:[] for k in ['full','chunked']};outputs={}
    for j in range(5):
        for k in (['full','chunked'] if j%2==0 else ['chunked','full']):
            t=time.perf_counter();r=render(x,-3,_chunk=480000 if k=='full' else CHUNK);timings[k].append(time.perf_counter()-t);outputs[k]=r
    print(json.dumps(dict(runtime=dict(python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__),rows=rows,negative=negative,benchmark=dict(seconds=10,median_seconds={k:float(np.median(v)) for k,v in timings.items()},trials=timings,max_pcm_delta=float(np.max(abs(outputs['full'].audio-outputs['chunked'].audio))),states={k:v.status for k,v in outputs.items()},max_oversampled_chunk_frames=16*(CHUNK+64),full_oversampled_frames=16*len(x),process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),indent=2))
if __name__=='__main__':main()
