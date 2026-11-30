"""CPU exploration only. Same thresholds, no real-corpus tuning, no accepted knowledge."""
import argparse,json,sys,pathlib,collections
import numpy as np,librosa,soundfile as sf
from acoustic import decode,SR
from features import harmonic_structure,NAMES,HOP
parser=argparse.ArgumentParser();parser.add_argument('--mix',type=pathlib.Path);parser.add_argument('--bass',type=pathlib.Path);parser.add_argument('--other',type=pathlib.Path);args=parser.parse_args()
if any((args.mix,args.bass,args.other)) and not all((args.mix,args.bass,args.other)):parser.error('supply all three private audio inputs or none')
hop=HOP
T=[];labels=[]
for root in range(12):
 for kind,third in [('maj',4),('min',3)]:
  v=np.zeros(12);v[[root,(root+third)%12,(root+7)%12]]=1
  T.append(v/np.linalg.norm(v));labels.append(NAMES[root]+':'+kind)
T=np.array(T)
def estimate(y,method):
 if method=='stft':
  S=np.abs(librosa.stft(y,n_fft=2048,hop_length=hop))
  c=librosa.feature.chroma_stft(S=S**2,sr=SR,hop_length=hop)
 else:
  h=librosa.effects.harmonic(y,margin=3)
  c=librosa.feature.chroma_cqt(y=h,sr=SR,hop_length=hop)
 dur=len(y)/SR;block=max(1,round(2*SR/hop));out=[]
 for i in range(0,c.shape[1],block):
  t0=i*hop/SR;t1=min((i+block)*hop/SR,dur)
  if t1<=t0:continue
  v=c[:,i:i+block].mean(axis=1);norm=np.linalg.norm(v);scores=T@v/norm if norm>1e-8 else np.zeros(24)
  idx=np.argsort(scores)[-2:][::-1];margin=scores[idx[0]]-scores[idx[1]]
  label=labels[idx[0]] if scores[idx[0]]>=.65 and margin>=.035 else None
  out.append((t0,t1,label))
 return out
# deterministic held synthetic chord truth: all 24 triads; independently fixed duration and seeded percussion/noise.
rng=np.random.default_rng(12345);t=np.arange(4*SR)/SR
fixtures=[]
for root in range(12):
 for kind,third in [('maj',4),('min',3)]:
  midi=[48+root,48+root+third,48+root+7]
  y=sum(.085*np.sin(2*np.pi*440*2**((m-69)/12)*t)+.035*np.sin(4*np.pi*440*2**((m-69)/12)*t) for m in midi)
  for k in range(0,len(t),SR//2):
   n=min(1102,len(t)-k);y[k:k+n]+=.16*rng.normal(size=n)*np.exp(-np.arange(n)/140)
  fixtures.append((NAMES[root]+':'+kind,y.astype(np.float32)))
res={}
for m in ('stft','harmonic_cqt'):
 c=collections.Counter()
 for label,y in fixtures:
  for _,_,guess in estimate(y,m):
   c['total']+=1;c['abstained' if guess is None else 'correct' if guess==label else 'wrong']+=1
 res[m]=dict(c)
print('SYNTHETIC_FIXED_TRUTH',json.dumps(res),flush=True)
# Only earlier retained first-song stem evidence, no new corpus intake or GPU work.
if args.mix is None:sys.exit(0)
y=decode(args.mix)
a=[decode(p) for p in (args.bass,args.other)]
assert max(abs(len(v)-len(y)) for v in a)<=SR
n=min(map(len,a));accomp=a[0][:n]+a[1][:n]
for name,v in [('mix',y),('bass_other',accomp)]:
 for m in ('stft','harmonic_cqt'):
  z=estimate(v,m);c=collections.Counter(x[2] or 'UNKNOWN' for x in z)
  print('PRIVATE_REAL_CANDIDATE',json.dumps({'signal':name,'method':m,'windows':len(z),'unknown':c['UNKNOWN'],'nonempty':len(z)-c['UNKNOWN'],'accuracy':None}),flush=True)
