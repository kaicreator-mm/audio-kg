"""Generated-fixture WAV file lab, not a real-source dispatcher or production ACU.
Reuse linked compressor and same SOS/FIR recurrence, stage disk output and publish
only after whole-input PCM identity and staged output readback. No overwrite.
"""
import argparse,hashlib,json,os,platform,tempfile
from dataclasses import asdict
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal,fft
import linked_block as l
import block_chain as c
import workflows as w
HERE=c.HERE
BASE='4a24e52b3713b9a12380641df96ce5d25225a203'
MAX_FRAMES=180*c.RATE

def fingerprint(digest,n,ch):return dict(sha256=digest.hexdigest(),shape=[n] if ch==1 else [n,ch],dtype='<f4')
def update(digest,a):digest.update(np.ascontiguousarray(a,dtype='<f4').tobytes())
def check_header(f):
    if f.format!='WAV' or f.subtype!='FLOAT' or f.samplerate!=c.RATE or f.channels not in (1,2) or not 12000<=f.frames<=MAX_FRAMES:raise ValueError('bounded 48k mono/stereo float WAV')
def scan(path,block):
    h=hashlib.sha256();n=0;peak=0.
    with sf.SoundFile(path) as f:
        check_header(f);ch=f.channels;frames=f.frames
        while len(a:=f.read(block,dtype='float32',always_2d=True)):
            if not np.isfinite(a).all() or np.max(abs(a))>1:raise ValueError('invalid PCM')
            update(h,a);n+=len(a);peak=max(peak,float(np.max(abs(a))))
        if n!=frames:raise ValueError('short read')
    return fingerprint(h,n,ch),peak

def render_generated(src,dst,expected,h,s=c.Settings(),block=8192,*,backend='scalar',cancel=None):
    """Only for caller-generated fixtures in private scratch; expected fingerprint
    is data integrity, not authority. No untrusted real source admission implied.
    Destination must not exist; failure publishes nothing, input is never written.
    Cancellation is checked between blocks and before publication, not durable.
    """
    src,dst=Path(src),Path(dst)
    if src.resolve()==dst.resolve() or os.path.lexists(dst):raise FileExistsError('destination must be new')
    if backend not in ('scalar','jit'):raise ValueError('backend')
    c.check(np.zeros(12000,dtype='f4'),h,s,block)
    ir=w.fp(h);n=0;completed=0;ih=hashlib.sha256();oh=hashlib.sha256();peak=0.;tmp=None
    def reject(reason):return dict(status='ABSTAIN',reason=reason,selected=False,completed_blocks=completed,frames_processed=n,scope='GENERATED_FIXTURES_ONLY',execution_authority=False)
    try:
        with sf.SoundFile(src) as reader:
            check_header(reader);frames=reader.frames;ch=reader.channels
            shape=[frames] if ch==1 else [frames,ch]
            if type(expected)!=dict or set(expected)!={'sha256','shape','dtype'} or expected['shape']!=shape or expected['dtype']!='<f4' or type(expected['sha256'])!=str or len(expected['sha256'])!=64:raise ValueError('input fingerprint geometry')
            sos=signal.butter(s.order,s.hz,fs=c.RATE,btype='highpass',output='sos')
            zi=np.zeros((len(sos),2,ch));hist=np.zeros((len(h)-1,ch));v=0.
            nfft=fft.next_fast_len(block+len(h)-1,real=True);H=fft.rfft(h.astype(float),nfft)[:,None]
            fd,name=tempfile.mkstemp(prefix='.r44-stage-',suffix='.wav',dir=dst.parent);os.close(fd);tmp=Path(name)
            with sf.SoundFile(tmp,'w',samplerate=c.RATE,channels=ch,format='WAV',subtype='FLOAT') as writer:
                while n<frames:
                    if cancel is not None and cancel(completed):return reject('CANCELLED')
                    count=min(block,frames-n);a=reader.read(count,dtype='float32',always_2d=True)
                    if len(a)!=count:return reject('SHORT_READ')
                    if not np.isfinite(a).all() or np.max(abs(a))>1:return reject('INPUT_RANGE')
                    update(ih,a)
                    try:
                        q,zi=signal.sosfilt(sos,a.astype(float),axis=0,zi=zi);q=c.quant(q)
                        d,v,_=l.compress(q[:,0] if ch==1 else q,s,v,backend)
                        if ch==1:d=d[:,None]
                        ext=np.concatenate((hist,d.astype(float)),axis=0);hist=ext[-(len(h)-1):].copy()
                        wet=fft.irfft(fft.rfft(ext,nfft,axis=0)*H,nfft,axis=0)[len(h)-1:len(h)-1+len(d)]
                        y=c.quant((1-s.wet)*d.astype(float)+s.wet*wet)
                    except ArithmeticError:return reject('STAGE_OUTPUT_RANGE')
                    writer.write(y);update(oh,y);peak=max(peak,float(np.max(abs(y))));n+=count;completed+=1
                if fingerprint(ih,n,ch)!=expected:return reject('INPUT_FINGERPRINT_MISMATCH')
                if w.fp(h)!=ir:raise ValueError('IR mutated')
        out=fingerprint(oh,n,ch)
        if scan(tmp,block)!=(out,peak):return reject('STAGED_READBACK_MISMATCH')
        if cancel is not None and cancel(completed):return reject('CANCELLED')
        with tmp.open('rb') as f:os.fsync(f.fileno())
        # Atomic create without overwriting an existing destination (same FS).
        os.link(tmp,dst)
        return dict(status='RENDERED',selected=True,frames_processed=n,completed_blocks=completed,input=expected,output=out,ir=ir,settings=asdict(s),block=block,backend=backend,sample_peak=peak,tail='CROPPED',scope='GENERATED_FIXTURES_ONLY',execution_authority=False)
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)

def write_fixture(path,n,ch,*,late=False,block=8192):
    """Generate bounded chunks directly to disk; no full-array fixture allocation."""
    digest=hashlib.sha256()
    with sf.SoundFile(path,'w',samplerate=c.RATE,channels=ch,format='WAV',subtype='FLOAT') as f:
        for start in range(0,n,block):
            ix=np.arange(start,min(start+block,n));t=ix/c.RATE
            a=(.22*np.sin(2*np.pi*440*t)+.06*np.sin(2*np.pi*1800*t))*(.7+.3*np.sin(2*np.pi*.67*t))
            b=.14*np.sin(2*np.pi*730*t)+.03*np.cos(2*np.pi*1450*t)
            if late:a=np.where(ix<n//2,0.,.9*np.sin(2*np.pi*1500*t));b=.2*a
            x=np.asarray(a if ch==1 else np.column_stack((a,b)),dtype='f4')
            f.write(x);update(digest,x)
    return fingerprint(digest,n,ch)

def settings(late=False):
    if late:return np.array([3.9,0.]),c.Settings(ratio=1.,wet=1.)
    h=np.zeros(12001);h[0]=1.;h[4000]=.35;h[-1]=-.17
    return h,c.Settings(hz=450.)

def evaluate():
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        d=Path(d)
        for ident,n,ch in [('mono-tail',96001,1),('stereo-24s',1152001,2),('stereo-60s',2880001,2),('late-range',96000,2),('wrong-hash',48000,1),('cancel',48000,2)]:
            src=d/(ident+'.wav');dst=d/(ident+'-out.wav');late=ident=='late-range'
            h,s=settings(late);fp=write_fixture(src,n,ch,late=late);expected=dict(fp)
            if ident=='wrong-hash':expected['sha256']='0'*64
            r=render_generated(src,dst,expected,h,s,8192,cancel=(lambda k:k>=3) if ident=='cancel' else None)
            row=dict(case=ident,frames=n,channels=ch,receipt=r,output_exists=dst.exists(),input_unchanged=scan(src,8192)[0]==fp,stage_clean=not list(d.glob('.r44-stage-*')))
            if r['selected'] and n<=30*c.RATE:
                x=sf.read(src,dtype='float32')[0];y=sf.read(dst,dtype='float32')[0];ref,rr=l.run(x,h,s,8192)
                row.update(reference=rr['output'],exact_pcm=bool(np.array_equal(y,ref)),rmse=c.rmse(y,ref))
            if r['selected'] and n>30*c.RATE:
                alt=d/(ident+'-alt.wav');ar=render_generated(src,alt,fp,h,s,12307)
                # Compare differing partitions chunkwise, no whole-array reads.
                se=0.;maxerr=0.;num=0
                with sf.SoundFile(dst) as a,sf.SoundFile(alt) as b:
                    while len(x:=a.read(8192,dtype='float32',always_2d=True)):
                        y=b.read(len(x),dtype='float32',always_2d=True);e=x.astype(float)-y;se+=float(np.sum(e*e));num+=e.size;maxerr=max(maxerr,float(np.max(abs(e))))
                row.update(alternate_receipt=ar,alternate_rmse=(se/num)**.5,alternate_max_error=maxerr)
            rows.append(row)
    return dict(format='audio-kg-r44-file-chain/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',execution_authority=False,quality='NOT_ASSESSED',runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=w.scipy.__version__,soundfile=sf.__version__,libsndfile=sf.__libsndfile_version__),source_sha256=w.sha((HERE/'file_chain.py').read_bytes()),linked_sha256=w.sha((HERE/'linked_block.py').read_bytes()),cases=rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);a=p.parse_args();r=evaluate()
    if a.action=='verify':
        assert r==json.loads((HERE/'FILE-RESULTS.json').read_text());print('PASS exact six-case replay')
    else:print(json.dumps(r,indent=2,allow_nan=False))
