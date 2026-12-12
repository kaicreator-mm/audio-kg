import json,sys,platform,time,resource
import numpy as np, scipy
from test_algorithms import voiced,tone,band_centroid,freq
from algorithms import cepstral_formant,phase_vocoder
from baseline_preopt import phase_vocoder as prior
formant=[]; stretch=[]; impulse=[]
for f0 in (100,120,200,280):
    x=voiced(f0); c=band_centroid(x)
    for ratio in (.85,1.15):
        r=cepstral_formant(x,ratio,f0)
        formant.append(dict(f0=f0,ratio=ratio,status=r.status,centroid_before_hz=float(c),centroid_after_hz=float(band_centroid(r.audio)),frames=len(r.audio)))
for f in (220,440,993):
    for ratio in (.8,1.25):
        x=tone(f); r=phase_vocoder(x,ratio)
        stretch.append(dict(input_hz=f,ratio=ratio,status=r.status,output_hz=float(freq(r.audio)),frames=len(r.audio),expected_frames=round(len(x)*ratio)))
for ratio in (.8,1.25):
    x=np.zeros(48000,np.float32); x[24000]=.8; r=phase_vocoder(x,ratio)
    impulse.append(dict(ratio=ratio,expected_frame=round(24000*ratio),actual_peak_frame=int(np.argmax(np.abs(r.audio))),peak=float(np.max(np.abs(r.audio)))))
x=voiced(n=480000); a=prior(x,1.2); b=phase_vocoder(x,1.2)
assert a.status==b.status=='RENDERED'
times={'old':[],'new':[]}
for _ in range(5):
    for key,fn in [('old',prior),('new',phase_vocoder)]:
        t=time.perf_counter(); y=fn(x,1.2); times[key].append(time.perf_counter()-t)
        assert y.status=='RENDERED'
e=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,source='synthetic only',gpu=0,formant=formant,stretch=stretch,impulse_negative=impulse,benchmark=dict(input_seconds=10,ratio=1.2,times_seconds=times,median_old_s=float(np.median(times['old'])),median_new_s=float(np.median(times['new'])),max_abs_output_difference=float(np.max(np.abs(a.audio-b.audio))),process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),quality='NOT_ASSESSED',execution_authority=False)
print(json.dumps(e,indent=2))
