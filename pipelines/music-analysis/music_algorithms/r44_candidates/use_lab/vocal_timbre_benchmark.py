"""Paired observed-window profile kernel, identical model and independent RHS."""
import json,time
import numpy as np
import vocal_timbre as v
import workflows as w

def run():
    x,_,notes=v.fixture(1);a,b,f,*_=notes[0];wins=[x[a+960:a+5760],x[b-5760:b-960]]
    def separate():return [v.profile(y,f) for y in wins]
    def shared():return v.paired_profiles(wins,f)
    old,new=separate(),shared();delta=max(float(np.max(abs(p[0]-q[0]))) for p,q in zip(old,new));residual=max(abs(p[1]-q[1]) for p,q in zip(old,new));assert delta<1e-12 and residual<1e-12
    times=[[],[]]
    for i in range(9):
        for j in (range(2) if i%2==0 else (1,0)):
            start=time.perf_counter()
            for _ in range(12): (separate,shared)[j]()
            times[j].append((time.perf_counter()-start)/12)
    a,b=[float(np.median(t)) for t in times];return dict(scope='two_4800_frame_observed_windows_profile_kernel_only',trials_seconds=times,separate_median_seconds=a,shared_median_seconds=b,speedup=a/b,max_amplitude_delta=delta,max_residual_delta=residual,source_sha256=w.sha(v.HERE.joinpath('vocal_timbre.py').read_bytes()),execution_authority=False)
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
