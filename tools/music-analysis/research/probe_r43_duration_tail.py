"""Frozen fresh synthetic diagnostic; local FFmpeg version only."""
import subprocess,json,hashlib,pathlib,sys
import numpy as np
from r43_duration_tail import reconcile, FADE

cases=[('steady',54321,50),('steady',83217,-50),('glide',72017,50),('glide',110003,-50),('quiet',71237,50),('quiet',100003,-50)]
rows=[]
for kind,n,c in cases:
    t=np.arange(n)/48000;u=np.arange(n)/(n-1)
    phi=2*np.pi*(185*t+(35*t*t/(n/48000) if kind=='glide' else 0))
    a=.19*(1+.19*np.sin(2*np.pi*4.7*t)) if kind=='glide' else .23
    if kind=='quiet': a=a*np.clip((1-u)/.17,0,1)
    x=(a*(np.sin(phi+.37)+.18*np.sin(2*phi+.11))).astype('<f4')
    native=round(48000*2**(c/1200));f=f'asetrate={native},aresample=48000,atempo={48000/native:.16g}'
    z=subprocess.run(['/usr/bin/ffmpeg','-hide_banner','-loglevel','error','-nostdin','-threads','1','-filter_threads','1','-f','f32le','-ar','48000','-ac','1','-i','pipe:0','-af',f,'-c:a','pcm_f32le','-f','f32le','pipe:1'],input=x.tobytes(),capture_output=True,check=True,timeout=20)
    assert not z.stderr and len(z.stdout)%4==0
    raw=np.frombuffer(z.stdout,dtype='<f4').copy();k=min(n,len(raw));d=len(raw)-n
    assert d and abs(d)<=960
    legacy=np.zeros(n,dtype='<f4');legacy[:k]=raw[:k]
    if d<0: legacy[k-FADE:k]*=np.linspace(1,0,FADE,dtype='<f4')
    y,r=reconcile(x,raw,tail_edit_allowed=True)
    assert len(y)==n and y[k-1]==0 and y[:k-FADE].tobytes()==raw[:k-FADE].tobytes()
    def rms(z):return float(np.sqrt(np.mean(z.astype(float)**2)))
    rows.append(dict(kind=kind,n=n,cents=c,raw_delta=d,legacy_terminal=float(legacy[-1]),cosine_terminal=float(y[-1]),legacy_join_slope=float(abs(legacy[k-1]-legacy[k-2])),cosine_join_slope=float(abs(y[k-1]-y[k-2])),legacy_tail_change_rms=rms(legacy[k-FADE:k]-raw[k-FADE:k]),cosine_tail_change_rms=rms(y[k-FADE:k]-raw[k-FADE:k]),prefix_equal=True,output_sha256=r['output_sha256']))
print(json.dumps(dict(cases=rows,python=sys.version,numpy=np.__version__,ffmpeg=subprocess.check_output(['/usr/bin/ffmpeg','-version'],text=True).splitlines()[0],ffmpeg_sha256=hashlib.sha256(pathlib.Path('/usr/bin/ffmpeg').read_bytes()).hexdigest()),indent=2))
