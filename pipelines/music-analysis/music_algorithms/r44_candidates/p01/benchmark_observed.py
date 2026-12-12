import json,time,statistics
import numpy as np
from scipy import signal
from observed_notes import observe,render
from test_observed_notes import tone

def bench():
    rows=[]
    for midi,nom in [(45,110),(57,220),(69,440)]:
        for detune in (-35,35):
            hz=nom*2**(detune/1200); x=tone(hz);r,f,k=render(x,[midi]); out=observe(r.audio[4800:-4800]);rows.append(dict(note=midi,input_cents=detune,estimate_error_cents=1200*np.log2(f/hz),output_error_cents=1200*np.log2(out/nom),status=r.status,frames=len(r.audio)))
    rng=np.random.default_rng(31); x=tone(220); times=[]
    for _ in range(7):
        t=time.perf_counter();observe(x);times.append(time.perf_counter()-t)
    # Known nominal 220 absent in an even-only harmonic signal: ambiguity.
    return dict(rows=rows,observe_median_s=statistics.median(times),missing_fundamental_nominal_hz=220,observed_hz=observe(tone(440)),noise_abstain=observe(rng.normal(0,.02,48000).astype(np.float32)) is None)
if __name__=='__main__':print(json.dumps(bench(),indent=2))
