"""Matched comparison of repeated versus shared prefix in two mastering forks."""
import json,statistics
from time import perf_counter
import numpy as np
from workflows import N,tone,mixcraft,production,composition,fp,grid,sha,ROOT
from pathlib import Path

def prefix(a,b):
    c=mixcraft.spectral_carve(b,a,2.,18.,1024);assert c.status=='RENDERED'
    d=mixcraft.priority_peak_mix(a,c.audio,.45,960);assert d.status=='RENDERED';return d.audio

def tail(x,local):
    r=production.oversampled_domain_limit(x,.4,120,480) if local else composition.uniform_peak_cap(x,20*np.log10(.4))
    assert r.status in ('RENDERED','IDENTITY');y=production.tpdf_dither(r.audio,16,88);assert y.status=='RENDERED';return y.audio

def compare():
    env=np.repeat([.65,1.,.8,1.],N//4);a=(tone(375,.34)*env).astype('f4');b=(tone(375,.22)+tone(3000,.20)).astype('f4')
    def repeated():return [tail(prefix(a,b),local) for local in (True,False)]
    def shared():
        x=prefix(a,b);return [tail(x,local) for local in (True,False)]
    old=repeated();new=shared();assert all(np.array_equal(x,y) for x,y in zip(old,new));times=[[],[]]
    for i in range(7):
        for j in ([0,1] if i%2==0 else [1,0]):
            start=perf_counter();v=(repeated,shared)[j]();times[j].append(perf_counter()-start);assert all(np.array_equal(x,y) for x,y in zip(old,v))
    m=[statistics.median(x) for x in times]
    return {'scope':'two actual in-memory mastering branches, excludes independent meter, receipts and filesystem; CPU; no persistent cache','recipe_sha256':sha(Path(__file__).read_bytes()),'workflows_sha256':sha((Path(__file__).parent/'workflows.py').read_bytes()),'trials':7,'frames':N,'repeated_prefix_calls':4,'shared_prefix_calls':2,'seconds':times,'medians_seconds':m,'speedup':m[0]/m[1],'outputs':[fp(x) for x in old],'max_delta':max(float(np.max(abs(x-y))) for x,y in zip(old,new)),'final_grid16':[grid(x) for x in old],'input':[fp(a),fp(b)]}
if __name__=='__main__':print(json.dumps(compare(),indent=2,allow_nan=False))
