import pathlib,sys,json,hashlib,math,statistics,csv,subprocess,time,io,bisect
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
import swift_f0
d=pathlib.Path(sys.argv[1]);py=sys.argv[2];p=d/"reference-pilot-v11";man=(p/"manifest.json").read_bytes()
assert hashlib.sha256(man).hexdigest()=="2074a4133ac7e3909bbb736fcacaedbb35a4900e88605431b832f6e0e3ec53ad"
m=swift_f0.SwiftF0(threads=1,spin=False);out=[]
meta=json.loads((d/"zenodo-7061507.json").read_text())
print("ANNOTATION_METADATA",meta["metadata"].get("description","")[:3500],flush=True)
for item in json.loads(man)["members"]:
 q=p/item["id"]
 for role,fn in (("audio","audio.wav"),("raw1","raw1.csv"),("extended1","extended1.csv")):
  assert hashlib.sha256((q/fn).read_bytes()).hexdigest()==item["members"][role]["sha256"]
 sr,x=wavfile.read(q/"audio.wav")
 assert x.dtype==np.int16 and x.ndim in (1,2)
 y=x.astype(np.float32)/32768
 if y.ndim==2:y=y.mean(axis=1)
 g=math.gcd(sr,16000);y=resample_poly(y,16000//g,sr//g).astype(np.float32);scale=max(1.,float(np.max(abs(y))));y/=scale
 np.save(q/"mono16k.npy",y,allow_pickle=False)
 t=time.monotonic();r=m.detect(y,16000);swift_time=time.monotonic()-t
 st=np.rint(r.timestamps*16000).astype(int);sv=np.where(r.confidence>=.5,r.pitch_hz,0.)
 # Existing pinned CPU runtime, same PCM; exact unpadded frame centers.
 code="""import numpy as np,librosa,sys,json,time
x=np.load(sys.argv[1],allow_pickle=False);s=time.monotonic()
f,v,p=librosa.pyin(x,fmin=65,fmax=1200,sr=16000,frame_length=2048,hop_length=512,center=False)
print(json.dumps({"seconds":time.monotonic()-s,"ticks":[1024+512*i for i in range(len(f))],"hz":[float(h) if a and np.isfinite(h) else 0. for h,a in zip(f,v)]},allow_nan=False))
"""
 a=json.loads(subprocess.check_output([py,"-B","-c",code,str(q/"mono16k.npy")],timeout=40))
 refs=[]
 for row in csv.DictReader(io.StringIO((q/"raw1.csv").read_text(encoding="utf-8-sig")),skipinitialspace=True):
  row={k.strip():v.strip() for k,v in row.items()};refs.append((round(float(row["Time (second)"])*16000),float(row["F0"])))
 assert refs and all(b[0]>a[0] for a,b in zip(refs,refs[1:]))
 rt=[t for t,h in refs]
 def nearest(ts,t):
  i=bisect.bisect_left(ts,t);return min([j for j in (i-1,i) if 0<=j<len(ts)],key=lambda j:(abs(ts[j]-t),j))
 # Same pYIN frame centers for both; nearest source label <=12 ms, nearest Swift <=8 ms; reject reuse.
 common=[];seen=set();seen_s=set()
 for t,h in zip(a["ticks"],a["hz"]):
  i=nearest(rt,t);j=nearest(st,t)
  if abs(rt[i]-t)>192 or abs(int(st[j])-t)>128:continue
  assert i not in seen and j not in seen_s;seen.add(i);seen_s.add(j)
  common.append((t,refs[i][1],h,float(sv[j])))
 def metrics(idx):
  c={"n":len(common),"voiced":0,"unvoiced":0,"detected":0,"false_voiced":0,"rpa":0,"rca":0,"correct_unvoiced":0}
  for z in common:
   ref,h=z[1],z[idx]
   if ref>0:
    c["voiced"]+=1
    if h>0:
     c["detected"]+=1;e=1200*math.log2(h/ref);c["rpa"]+=abs(e)<=50;c["rca"]+=abs((e+600)%1200-600)<=50
   else:
    c["unvoiced"]+=1;c["false_voiced"]+=h>0;c["correct_unvoiced"]+=h==0
  return c
 z={"id":item["id"],"duration_seconds":len(y)/16000,"native_sr":sr,"reference_rows":len(refs),"common":len(common),"pyin":metrics(2),"swift":metrics(3),"pyin_seconds":a["seconds"],"swift_seconds":swift_time,"scale_divisor":scale}
 out.append(z);print("DEV_CASE",json.dumps(z),flush=True)
report={"scope":"DEVELOPMENT_ONLY_REFERENCE_PROVENANCE_AND_MODEL_EXPOSURE_UNRESOLVED","manifest_sha256":hashlib.sha256(man).hexdigest(),"rows":out,"common_clock":"pYIN unpadded 2048/512 centers; raw1 nearest <=12ms and Swift nearest <=8ms; no reuse","independent_accuracy":"NOT_ASSESSED"}
b=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(d/"swift-vocalset-dev-pilot.json").write_bytes(b)
print("RESULT",hashlib.sha256(b).hexdigest(),json.dumps({"n":len(out),"seconds":sum(x["duration_seconds"] for x in out),"common":sum(x["common"] for x in out),"pyin":{k:sum(x["pyin"][k] for x in out) for k in out[0]["pyin"]},"swift":{k:sum(x["swift"][k] for x in out) for k in out[0]["swift"]},"pyin_seconds":sum(x["pyin_seconds"] for x in out),"swift_seconds":sum(x["swift_seconds"] for x in out)}),flush=True)
