import hashlib,json,time,sys
import numpy as np
from music_algorithms.r5_demucs_native import separate_native_44100
r=44100;t=np.arange(2*r)/r
# deliberately synthetic mixture, not a realistic singing benchmark
v=.12*np.sin(2*np.pi*220*t)+.045*np.sin(2*np.pi*440*t)
o=.10*np.sin(2*np.pi*330*t)+.03*np.sin(2*np.pi*110*t)
m=np.stack([v+o,.85*v+.7*o],axis=1).astype("<f4")
h=hashlib.sha256(m.tobytes()).hexdigest()
s=time.monotonic()
stems,comp,e=separate_native_44100(m,expected_pcm_sha256=h,model_dir=sys.argv[1],clock_id="synthetic-2s")
assert hashlib.sha256(m.tobytes()).hexdigest()==h
assert e["frames"]==len(m) and comp.shape==m.shape
assert e["complement_residual"]<1e-10
assert not e["edit_eligible"]
e["wall_seconds"]=time.monotonic()-s
e["fixture"]="SYNTHETIC_HARMONIC_SMOKE_NOT_VOCAL_QUALITY"
print(json.dumps(e,sort_keys=True))
