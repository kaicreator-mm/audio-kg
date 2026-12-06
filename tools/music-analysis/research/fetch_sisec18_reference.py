"""Bounded public SiSEC18-MUS 7s excerpt retrieval for educational evaluation.
Original corpus restrictions retained. Select fixed first two test STEMS
members by sorted path, before inspecting audio or results. Never commit audio.
"""
import hashlib,io,json,pathlib,sys,urllib.request,zipfile
URL="https://zenodo.org/api/records/3270814/files/MUSDB18-7-STEMS.zip/content"
SIZE=147209385
MD5_METADATA="dc2bdfac5b46ce742bd60009866758a5"
class Range(io.RawIOBase):
    def __init__(self):self.p=0;self.transferred=0
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.p
    def seek(self,o,w=0):
        self.p=o if w==0 else self.p+o if w==1 else SIZE+o
        if not 0<=self.p<=SIZE:raise ValueError("seek")
        return self.p
    def read(self,n=-1):
        n=min(n if n>=0 else SIZE-self.p,SIZE-self.p)
        if n<=0:return b""
        if n>4*1024**2:raise ValueError("range bound")
        a,b=self.p,self.p+n-1
        with urllib.request.urlopen(urllib.request.Request(URL,headers={"Range":f"bytes={a}-{b}","Accept-Encoding":"identity"}),timeout=30) as f:
            if f.status!=206 or f.headers["Content-Range"]!=f"bytes {a}-{b}/{SIZE}":raise ValueError("range response")
            data=f.read(n+1)
        if len(data)!=n:raise ValueError("truncated range")
        self.p+=n;self.transferred+=n;return data
def fetch(root):
    root.mkdir(mode=0o700,parents=True,exist_ok=True);f=Range();rows=[]
    with zipfile.ZipFile(f) as z:
        chosen=sorted(i.filename for i in z.infolist() if "test" in pathlib.PurePosixPath(i.filename).parts and i.filename.endswith(".stem.mp4") and not i.filename.startswith("__MACOSX/"))[:2]
        if len(chosen)!=2:raise ValueError("test member inventory")
        print("FIXED_MEMBERS",json.dumps(chosen),flush=True)
        for i,name in enumerate(chosen,1):
            info=z.getinfo(name);raw=z.read(info);dst=root/f"reference-{i:02d}.stem.mp4";dst.write_bytes(raw)
            row=dict(member=name,local=dst.name,bytes=len(raw),crc32=f"{info.CRC:08x}",sha256=hashlib.sha256(raw).hexdigest());rows.append(row);print(json.dumps(row),flush=True)
    m=dict(source="https://zenodo.org/records/3270814",original_license="MUSDB18 educational use only; no commercial use without copyright holders permission",excerpt_metadata_license="CC BY 4.0",archive_md5_metadata=MD5_METADATA,archive_md5_verified=False,selection="first two sorted test .stem.mp4 members",transferred=f.transferred,rows=rows)
    (root/"reference-manifest.json").write_text(json.dumps(m,sort_keys=True,indent=2));return m
if __name__=="__main__":fetch(pathlib.Path(sys.argv[1]))
