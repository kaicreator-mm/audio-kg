import io, json, pathlib, urllib.request, zipfile, hashlib, re
ROOT=pathlib.Path(__file__).parent
BASE='https://zenodo.org/api/records/3371780/files/'
class RangeFile(io.RawIOBase):
 def __init__(self,name,size): self.url=BASE+name+'/content';self.size=size;self.pos=0;self.transferred=0
 def readable(self):return True
 def seekable(self):return True
 def tell(self):return self.pos
 def seek(self,offset,whence=0):
  self.pos=offset if whence==0 else self.pos+offset if whence==1 else self.size+offset
  if not 0<=self.pos<=self.size:raise ValueError('seek')
  return self.pos
 def read(self,n=-1):
  n=self.size-self.pos if n<0 else min(n,self.size-self.pos)
  if n<=0:return b''
  if n>16*1024**2:raise ValueError('bounded range')
  a,b=self.pos,self.pos+n-1
  req=urllib.request.Request(self.url,headers={'Range':f'bytes={a}-{b}','Accept-Encoding':'identity'})
  with urllib.request.urlopen(req,timeout=20) as f:
   if f.status!=206 or f.headers.get('Content-Range')!=f'bytes {a}-{b}/{self.size}':raise ValueError('range response drift')
   x=f.read(n+1)
  if len(x)!=n:raise ValueError('range length')
  self.pos+=n;self.transferred+=n;return x
with urllib.request.urlopen('https://zenodo.org/api/records/3371780',timeout=15) as f: meta=json.load(f)
assert meta['metadata']['license']['id']=='cc-by-4.0'
files={x['key']:x for x in meta['files']}
ids=['03_BN3-119-G_solo','00_BN1-129-Eb_solo','01_BN1-129-Eb_solo']
out=[]
for name,suffix in [('annotation.zip','.jams'),('audio_mono-mic.zip','_mic.wav')]:
 f=RangeFile(name,files[name]['size'])
 with zipfile.ZipFile(f) as z:
  print(name,'entries',len(z.infolist()),flush=True)
  for id in ids:
   matches=[i for i in z.infolist() if pathlib.PurePosixPath(i.filename).name==id+suffix]
   if len(matches)!=1:print('missing',id,suffix,flush=True);continue
   i=matches[0];assert i.file_size<16*1024**2
   data=z.read(i);p=ROOT/(id+suffix);p.write_bytes(data)
   row={'archive':name,'archive_md5':files[name].get('checksum'),'member':i.filename,'bytes':len(data),'crc32':format(i.CRC,'08x'),'sha256':hashlib.sha256(data).hexdigest()};out.append(row);print(json.dumps(row),flush=True)
 print('transferred',f.transferred,flush=True)
(ROOT/'original_inputs.json').write_text(json.dumps({'source':'https://zenodo.org/records/3371780','license':'CC-BY-4.0','members':out},indent=2))
