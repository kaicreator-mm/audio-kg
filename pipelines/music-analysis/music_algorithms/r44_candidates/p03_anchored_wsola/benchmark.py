import json,time,statistics,sys
from pathlib import Path
import numpy as np
from anchored_wsola import render,gap
from test_anchored_wsola import tone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p03_anchored_pv'))
from anchored_pv import render as pv

def bench():
    rows=[]
    for s in (.9,1.05,1.1):
        for anchors in ([48000],[36000,84000]):
            x=tone(144000)
            for a in anchors:x[a]=.85
            y=render(x,s,anchors);z=pv(x,s,anchors);b=gap(x,round(len(x)*s));offs=[]; exact=[]
            for a,m in zip(anchors,y.anchors):
                lo=m-1440; hi=m+1441; offs.append(int(np.argmax(abs(b[lo:hi]))+lo-m));exact.append(bool(np.array_equal(y.audio[m-480:m+481],x[a-480:a+481])))
            rows.append(dict(stretch=s,anchors=anchors,status=y.status,exact=exact,unanchored_peak_offset=offs,frames=len(y.audio),pv_status=z.status))
    # Source with no impulse at anchor: check seam artifact against source.
    x=tone(144000);r=render(x,1.1,[48000]); m=r.anchors[0];delta=np.diff(r.audio[m-960:m+961]);src=np.diff(x[48000-960:48000+961]);
    x=tone(480000);times=[];pt=[]
    for _ in range(5):
        t=time.perf_counter();render(x,1.1,[120000,360000]);times.append(time.perf_counter()-t);t=time.perf_counter();pv(x,1.1,[120000,360000]);pt.append(time.perf_counter()-t)
    return dict(rows=rows,seam_step_max=float(max(abs(delta))),source_step_max=float(max(abs(src))),ten_second_wsola_median_s=statistics.median(times),ten_second_pv_median_s=statistics.median(pt))
if __name__=='__main__':print(json.dumps(bench(),indent=2))
