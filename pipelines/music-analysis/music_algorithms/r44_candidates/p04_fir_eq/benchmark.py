import json,time,sys,resource
import numpy as np, scipy
from r44_fir_eq import *
from test_r44_fir_eq import tone,gain_db
from scipy.signal import lfilter
rows=[]
for hz in (250,500,1000,4000,12000):
    for db in (-9,9):
        x=tone(hz); t=time.perf_counter(); y,r=render(x,[Band(hz,1,db)]);elapsed=time.perf_counter()-t
        rows.append(dict(hz=hz,target_db=db,measured_db=float(gain_db(y,x)),response_error_db=r['response_error_db'],state=r['state'],elapsed_s=elapsed))
# Challenging but allowed values: explicit rejection is a valid outcome, not a pass.
x=tone(250)
_,narrow=render(x,[Band(250,4,-12)])
x=tone(650); b=Band(1000,1,9);A=10**(b.gain_db/40);w=2*np.pi*b.hz/RATE;a=np.sin(w)/(2*b.q);c=-2*np.cos(w)
y,r=render(x,[b]); iir=lfilter([1+a*A,c,1-a*A],[1+a/A,c,1-a/A],x)
s=slice(4096,-4096)
print(json.dumps({'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'scipy':scipy.__version__},'cases':rows,'max_center_error_db':max(abs(v['target_db']-v['measured_db']) for v in rows),'max_response_error_db':max(v['response_error_db'] for v in rows),'max_rtf':max(v['elapsed_s'] for v in rows),'iir_magnitude_delta_db':float(abs(gain_db(y,x)-gain_db(iir,x))),'iir_relative_waveform_difference':float(np.linalg.norm(y[s]-iir[s])/np.linalg.norm(y[s])),'narrow_case':narrow,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'gpu':0,'actual_dev':0},indent=2))
