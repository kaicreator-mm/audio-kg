"""Reference-only rhythm route comparison; no thresholds fitted to labels."""
import hashlib,json,math,sys,time,wave
from pathlib import Path
import numpy as np
import librosa
from scipy.signal import find_peaks
from music_algorithms import resampling,features
from evaluate_guitarset_original import IDS, PINS, match_beats
ROUTES=('DEFAULT','MEDIAN_ONSET','PERCUSSIVE_ONSET','PLP')
SCOPES=((0,12,'DEVELOPMENT'),(12,22,'HELD_OUT_TIME_SAME_RECORDING'))
def evaluate(root):
 rows=[]
 for id in IDS:
  for name in (id+'.jams',id+'_mic.wav'):
   if hashlib.sha256((root/name).read_bytes()).hexdigest()!=PINS[name]:raise ValueError('source pin')
  j=json.loads((root/(id+'.jams')).read_text());ref=sorted({float(z['time']) for a in j['annotations'] if a['namespace']=='beat_position' for z in a['data']})
  with wave.open(str(root/(id+'_mic.wav')),'rb') as w:
   if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,44100) or w.getnframes()<22*44100:raise ValueError('geometry')
   pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype('<f4')[:,None]/32768
  for a,b,scope in SCOPES:
   t=time.monotonic();x=pcm[a*44100:b*44100];y,_=resampling.resample_pcm(x,44100,22050);y=y[:,0];r=22050;hop=512
   ref_local=[v-a for v in ref if a<=v<b]
   pred={}
   _,beats,_=features.observe(y,r);pred['DEFAULT']=np.array(beats)/r
   env=librosa.onset.onset_strength(y=y,sr=r,hop_length=hop,aggregate=np.median)
   _,beat=librosa.beat.beat_track(onset_envelope=env,sr=r,hop_length=hop);pred['MEDIAN_ONSET']=beat*hop/r
   yp=librosa.effects.percussive(y)
   envp=librosa.onset.onset_strength(y=yp,sr=r,hop_length=hop)
   _,beat=librosa.beat.beat_track(onset_envelope=envp,sr=r,hop_length=hop);pred['PERCUSSIVE_ONSET']=beat*hop/r
   env0=librosa.onset.onset_strength(y=y,sr=r,hop_length=hop)
   pulse=librosa.beat.plp(onset_envelope=env0,sr=r,hop_length=hop)
   pred['PLP']=find_peaks(pulse)[0]*hop/r
   metrics={}
   for name in ROUTES:
    p=[float(v) for v in pred[name] if 0<=v<b-a]
    m=match_beats(p,ref_local);m['f1']=2*m['matched']/(m['predicted']+m['reference']) if m['predicted']+m['reference'] else None
    m['times']=p;metrics[name]=m
   row=dict(id=id,scope=scope,interval=[a,b],reference_times=ref_local,routes=metrics,wall_seconds=time.monotonic()-t)
   rows.append(row);print(json.dumps({**row,'routes':{k:{a:b for a,b in v.items() if a!='times'} for k,v in metrics.items()},'reference_times':len(ref_local)}),flush=True)
 return dict(format='guitarset-beat-route-comparison/1',routes=list(ROUTES),rows=rows,acceptedClaims=0)
if __name__=='__main__':
 root=Path(sys.argv[1]);z=evaluate(root);(root/'beat_route_result.json').write_text(json.dumps(z,sort_keys=True,allow_nan=False))
