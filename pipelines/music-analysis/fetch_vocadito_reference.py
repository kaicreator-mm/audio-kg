import io,urllib.request,zipfile,hashlib,json,pathlib,re
ROOT=pathlib.Path(__file__).parent/'vocadito_ref';ROOT.mkdir(exist_ok=True)
URL='https://zenodo.org/api/records/5578807/files/vocadito.zip/content'
IDS=(1,15,30)
class F(io.RawIOBase):
 def __init__(self):self.p=0;self.size=58492257;self.transferred=0
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.p
 def seek(self,o,w=0):
  self.p=o if w==0 else self.p+o if w==1 else self.size+o
  if not 0<=self.p<=self.size:raise ValueError('seek')
  return self.p
 def read(self,n=-1):
  n=min(n if n>=0 else self.size-self.p,self.size-self.p)
  if n<=0:return b''
  if n>8*1024**2:raise ValueError('bounded range')
  a,b=self.p,self.p+n-1
  with urllib.request.urlopen(urllib.request.Request(URL,headers={'Range':f'bytes={a}-{b}','Accept-Encoding':'identity'}),timeout=25) as f:
   assert f.status==206 and f.headers['Content-Range']==f'bytes {a}-{b}/{self.size}';x=f.read(n+1)
  assert len(x)==n;self.p+=n;self.transferred+=n;return x
f=F();rows=[]
with zipfile.ZipFile(f) as z:
 for i in z.infolist():
  name=i.filename
  if name.startswith('__MACOSX/') or i.is_dir():continue
  if not (name.endswith('README.txt') or name.lower().endswith('.csv') or name.lower().endswith('.wav')):continue
  if not (name.endswith('README.txt') or any(re.search(r'vocadito_'+str(k)+r'(?:_|\.)',name) for k in IDS) or ('metadata' in name.lower())):continue
  if '/Lyrics/' in name:continue
  data=z.read(i);p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  row=dict(member=name,bytes=len(data),crc32=format(i.CRC,'08x'),sha256=hashlib.sha256(data).hexdigest());rows.append(row);print(json.dumps(row),flush=True)
  if name.endswith('README.txt'):print(data.decode(errors='replace')[:3000],flush=True)
print('transferred',f.transferred,flush=True)
(ROOT/'inputs.json').write_text(json.dumps(dict(source='https://zenodo.org/records/5578807',license='CC-BY-4.0',archive_md5='dea40fd18f14d899643c4ba221b33a46',ids=IDS,members=rows),indent=2))
