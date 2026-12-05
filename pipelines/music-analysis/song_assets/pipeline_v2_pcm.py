"""P02 immutable PCM artifacts; existing ledger owns receipt and lifecycle.

No new database, dispatcher, external upload or production authorization.
Artifacts are local, content addressed, and reopened against external receipt
pins and current source access. Resample whole prepared stream before slicing
so adjacent intervals share filter context and a single coordinate mapping.
"""
import hashlib,json,math,os,pathlib,tempfile
import numpy as np
import scipy
from scipy.signal import resample_poly
import sap
import sap_v2_contract as c
import pipeline_v2_intent as p
from pipeline_v2_prepare import verify_pcm

CAP=192*1024**2

def digest(b):return hashlib.sha256(b).hexdigest()

def _store(root,raw,sha):
    root=pathlib.Path(root)
    c.need(root.is_dir() and not root.is_symlink() and c.pin(sha) and digest(raw)==sha
           and 0<len(raw)<=CAP,"PCM artifact store")
    dst=root/(sha+".f32le")
    if dst.exists() or dst.is_symlink():
        c.need(dst.is_file() and not dst.is_symlink() and dst.stat().st_size==len(raw)
               and c.file_sha(dst)==sha,"existing PCM artifact drift")
        return dst
    fd,tmp=tempfile.mkstemp(prefix=".pcm-",dir=root)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        try:os.link(tmp,dst)
        except FileExistsError:
            c.need(dst.is_file() and not dst.is_symlink() and dst.stat().st_size==len(raw)
                   and c.file_sha(dst)==sha,"existing PCM artifact drift")
        if os.name=="posix":
            d=os.open(root,os.O_RDONLY); 
            try:os.fsync(d)
            finally:os.close(d)
    finally:
        os.unlink(tmp)
    return dst

def _load(root,sha,frames,channels):
    root=pathlib.Path(root);c.need(root.is_dir() and not root.is_symlink() and c.pin(sha),"PCM artifact root")
    n=frames*channels*4
    f=root/(sha+".f32le")
    c.need(type(frames) is int and frames>0 and channels in (1,2)
           and 0<n<=CAP and f.is_file() and not f.is_symlink() and f.stat().st_size==n,"PCM artifact size")
    raw=f.read_bytes()
    c.need(len(raw)==n and digest(raw)==sha,"PCM artifact bytes")
    a=np.frombuffer(raw,dtype="<f4").reshape(frames,channels)
    c.need(np.isfinite(a).all(),"PCM artifact finite")
    return a

def persist(root,prepared,pcm,expected_sha,source):
    obj=verify_pcm(prepared,pcm,expected_sha,source)
    h=obj["native"]["decoded_pcm_sha256"]
    _store(root,pcm.tobytes(order="C"),h)
    return c.canonical(dict(format="audio-kg-shared-native-pcm/1",prepared_sha256=expected_sha,
        source=source,clock=obj["clock"],pcm_sha256=h,pcm_bytes=obj["native"]["decoded_pcm_bytes"]))

def restore(root,receipt,expected_receipt_sha,prepared,expected_sha,source,path,*,authorize):
    c.need(c.pin(expected_receipt_sha) and digest(receipt)==expected_receipt_sha,"PCM receipt anchor")
    actual=p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    c.need(actual==source and callable(authorize) and authorize(actual) is True,"PCM current source authority")
    obj=json.loads(receipt)
    c.need(obj.get("format")=="audio-kg-shared-native-pcm/1" and c.canonical(obj)==receipt
           and obj["prepared_sha256"]==expected_sha and obj["source"]==source,"PCM receipt identity")
    clock=obj["clock"];c.clock_check(clock)
    pcm=_load(root,obj["pcm_sha256"],clock["frame_count"],clock["source_channels"])
    current=verify_pcm(prepared,pcm,expected_sha,source)
    c.need(current["clock"]==clock and obj["pcm_bytes"]==pcm.nbytes,"PCM receipt geometry")
    return pcm

def resample(root,prepared,pcm,expected_sha,source,target_rate,*,authorize):
    obj=verify_pcm(prepared,pcm,expected_sha,source)
    c.need(callable(authorize) and authorize(source) is True,"resampling authority")
    clock=obj["clock"];R=clock["sample_rate_hz"];N=clock["frame_count"];C=clock["source_channels"]
    c.need(type(target_rate) is int and 8000<=target_rate<=96000,"resampling rate")
    M=sap.mapped(N,R,target_rate)
    c.need(0<M*C*4<=CAP,"resampling byte bound")
    d=math.gcd(R,target_rate);up=target_rate//d;down=R//d
    method=dict(format="audio-kg-polyphase-resample/1",scipy=scipy.__version__,numpy=np.__version__,
                up=up,down=down,window=["kaiser",5.0],padtype="constant",channel_policy="preserve",
                rounding="source-frame*target-rate/source-rate; ties-even; trim tail only",
                filter_context="whole prepared PCM")
    if R==target_rate:out=pcm
    else:out=resample_poly(pcm,up,down,axis=0,window=("kaiser",5.0),padtype="constant")[:M]
    out=np.ascontiguousarray(out,dtype="<f4")
    c.need(out.shape==(M,C) and np.isfinite(out).all(),"resampling geometry")
    raw=out.tobytes();h=digest(raw);_store(root,raw,h)
    rec=dict(format="audio-kg-shared-resampled-pcm/1",prepared_sha256=expected_sha,
             source_sha256=source["content_sha256"],input_pcm_sha256=obj["native"]["decoded_pcm_sha256"],
             clock=clock,target_rate_hz=target_rate,target_frames=M,channels=C,
             method=method,method_sha256=p.digest(method),pcm_sha256=h,pcm_bytes=len(raw))
    return c.canonical(rec),out

def region(root,receipt,expected_receipt_sha,prepared,expected_sha,source,path,start,end,*,authorize):
    c.need(c.pin(expected_receipt_sha) and digest(receipt)==expected_receipt_sha,"resampling receipt anchor")
    actual=p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    c.need(actual==source and callable(authorize) and authorize(actual) is True,"resampling current source authority")
    c.need(c.pin(expected_sha) and digest(prepared)==expected_sha,"prepared receipt anchor")
    obj=json.loads(receipt);native=json.loads(prepared)
    c.need(c.canonical(native)==prepared and native["source"]==source and
           c.canonical(obj)==receipt and obj["format"]=="audio-kg-shared-resampled-pcm/1"
           and obj["prepared_sha256"]==expected_sha and obj["source_sha256"]==source["content_sha256"]
           and obj["input_pcm_sha256"]==native["native"]["decoded_pcm_sha256"]
           and obj["clock"]==native["clock"] and obj["method_sha256"]==p.digest(obj["method"]),
           "resampling receipt identity")
    clock=obj["clock"];c.clock_check(clock);R=clock["sample_rate_hz"];N=clock["frame_count"]
    S=obj["target_rate_hz"];M=obj["target_frames"];C=obj["channels"]
    c.need(type(S) is int and 8000<=S<=96000 and M==sap.mapped(N,R,S)
           and C==clock["source_channels"] and obj["pcm_bytes"]==M*C*4,"resampling receipt geometry")
    a,b=sap.map_interval(start,end,N,R,S,M)
    pcm=_load(root,obj["pcm_sha256"],M,C)
    return pcm[a:b],dict(source_start_frame=start,source_end_frame=end,target_start_frame=a,target_end_frame=b,
                         target_rate_hz=S,resampling_receipt_sha256=expected_receipt_sha)
