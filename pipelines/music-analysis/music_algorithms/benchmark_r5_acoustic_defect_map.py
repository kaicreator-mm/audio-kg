import hashlib,time,json,numpy as np
from music_algorithms.r5_acoustic_defect_map import defect_map
r=44100;n=180*r;t=np.arange(n,dtype=np.float64)/r
x=np.stack([.2*np.sin(2*np.pi*440*t),.15*np.sin(2*np.pi*660*t)],axis=1).astype("<f4");del t
s=time.monotonic();out=defect_map(x,r,expected_pcm_sha256=hashlib.sha256(x.tobytes()).hexdigest(),clock_id="synthetic-180s")
print(json.dumps(dict(seconds=180,wall_seconds=round(time.monotonic()-s,3),frames=n,events=len(out["events"]),peak=out["peak_measurement"],edit_eligible=out["edit_eligible"])))
