"""Per-source snapshot, bounded decode and one shared feature context.

One exact source -> one immutable private snapshot -> one mono decode -> one
STFT/chroma/onset/centroid. The independent stereo decode is kept (production
stereo proxies need it) and only runs for exactly two source channels.
Arrays handed to consumers are backed by immutable bytes and keep the C/F
layout the producer's functions see; nothing is shared across sources.
"""
import collections,hashlib,json,os,pathlib,signal,stat,subprocess,threading
import numpy as np
import librosa
from .input_integrity import validate_wav
from .contracts import SR,HOP,N_FFT,MIN_SECONDS,MAX_SECONDS,MAX_BYTES,RETAINED_BUDGET,RECIPE,Reject,check,sha_file,valid_hash,finite
P=pathlib.Path
CHUNK=1<<20
MODES={'mono':'mono','stereo':'stereo'}

class SourceSnapshot:
    """Private, immutable copy of one source file; content is its only identity."""
    def __init__(self,src,workdir,expected_sha=None):
        src=P(src);st=src.lstat()
        check(stat.S_ISREG(st.st_mode),'SOURCE_NOT_REGULAR',str(src))
        check(0<st.st_size<=MAX_BYTES,'SOURCE_SIZE_OUT_OF_PROFILE',st.st_size)
        if expected_sha is not None:check(valid_hash(expected_sha),'EXPECTED_PIN_INVALID')
        self.src=src;self.src_stat=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
        workdir=P(workdir);tmp=workdir/'snapshot.part';h=hashlib.sha256();size=0
        with open(src,'rb') as fi,open(tmp,'xb') as fo:
            for chunk in iter(lambda:fi.read(CHUNK),b''):
                check(size+len(chunk)<=min(st.st_size,MAX_BYTES),'SOURCE_SIZE_DRIFT_DURING_SNAPSHOT')
                h.update(chunk);fo.write(chunk);size+=len(chunk)
            fo.flush();os.fsync(fo.fileno())
        os.chmod(tmp,0o400);self.path=workdir/('snapshot'+src.suffix.lower());os.rename(tmp,self.path)
        self.sha256=h.hexdigest();self.size=size
        check(size==st.st_size,'SOURCE_SIZE_DRIFT_DURING_SNAPSHOT',{'before':st.st_size,'copied':size})
        if expected_sha is not None:check(self.sha256==expected_sha,'EXPECTED_CONTENT_MISMATCH')
        validate_wav(self.path)
    def verify(self):
        st=self.path.lstat()
        check(stat.S_ISREG(st.st_mode) and st.st_size==self.size and sha_file(self.path)==self.sha256,'SNAPSHOT_DRIFT')
    def verify_original(self):
        """Input source SHA256 re-checked after analysis: the analyzed bytes still are the source."""
        try:st=self.src.lstat()
        except OSError as e:raise Reject('ORIGINAL_VANISHED',type(e).__name__) from e
        check((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)==self.src_stat,'ORIGINAL_STAT_DRIFT')
        check(sha_file(self.src)==self.sha256,'ORIGINAL_CONTENT_DRIFT')

def _kill_tree(proc):
    try:os.killpg(proc.pid,signal.SIGKILL)
    except (AttributeError,OSError,PermissionError):proc.kill()

def run_decoder(args,timeout,cap_bytes):
    """Run FFmpeg with a hard cap on buffered output: exceeding it kills the
    decoder instead of allocating first and checking afterwards."""
    proc=subprocess.Popen([str(a) for a in args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    box=bytearray();err=bytearray();overflow=[]
    def reader():
        while True:
            chunk=proc.stdout.read1(CHUNK) if hasattr(proc.stdout,'read1') else proc.stdout.read(CHUNK)
            if not chunk:break
            if len(box)+len(chunk)>cap_bytes:overflow.append(len(box)+len(chunk));_kill_tree(proc);break
            box.extend(chunk)
    def errors():
        while True:
            chunk=proc.stderr.read(4096)
            if not chunk:break
            err.extend(chunk);del err[:-4096]
    t=threading.Thread(target=reader,daemon=True);e=threading.Thread(target=errors,daemon=True);t.start();e.start()
    try:
        try:proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:_kill_tree(proc);proc.wait(30);raise Reject('DECODER_TIMEOUT',{'timeout_s':timeout}) from None
        t.join(60);e.join(5)
        if overflow:raise Reject('DECODE_OUTPUT_EXCEEDS_BOUND',{'cap_bytes':cap_bytes,'saw_at_least':overflow[0]})
        check(not t.is_alive() and not e.is_alive(),'DECODER_READER_INCOMPLETE')
        if proc.returncode!=0 or err:raise Reject('DECODER_FAILED',{'rc':proc.returncode,'stderr':bytes(err).decode('utf-8','replace')[-512:]})
        return bytes(box)
    finally:proc.stdout.close();proc.stderr.close()   # no leaked pipe on any failure path

class DecodeContext:
    """Exact stream/rate/channel recipe, one mono PCM decode, lazy stereo."""
    def __init__(self,snapshot,runtime,recipe=RECIPE):
        self.snapshot=snapshot;self.runtime=runtime;self.recipe=recipe
        self.meta,self.stream_exact=self._probe()
        d=self.meta['duration_s']
        check(finite(d) and MIN_SECONDS<=d<=MAX_SECONDS,'DURATION_OUT_OF_SCOPE',{'duration_s':d,'bound_s':MAX_SECONDS})
        self.counts=collections.Counter();self.retained_bytes=0;self.budget=RETAINED_BUDGET
        self.max_buffered_bytes=0;self._y=None;self._stereo=None
    def ffmpeg_argv(self,mode):
        # Same option order as the pinned producer; only -t carries the candidate bound.
        r=self.recipe
        return [self.runtime.ffmpeg,*r['ffmpeg_options'],'-i',self.snapshot.path,*r['input_options'],*r[mode],r['output']]
    def _probe(self):
        cmd=[self.runtime.ffprobe,'-v','error','-select_streams','a:0','-show_entries','stream=sample_rate,channels,codec_name,duration_ts,time_base:format=duration','-of','json',str(self.snapshot.path)]
        try:out=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30).stdout
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:
            detail=e.stderr.decode('utf-8','replace')[-512:] if isinstance(e,subprocess.CalledProcessError) else 'timeout'
            raise Reject('PROBE_FAILED',detail) from e
        data=json.loads(out)
        check(data.get('streams'),'NO_AUDIO_STREAM')
        s=data['streams'][0]
        check(str(s.get('sample_rate','')).isdigit() and str(s.get('channels','')).isdigit() and s.get('codec_name'),'STREAM_METADATA_INVALID')
        exact=None
        if str(s.get('duration_ts','')).isdigit() and '/' in s.get('time_base',''):
            num,den=s['time_base'].split('/');num,den=int(num),int(den)
            # Exact container sample count only when the stream time base is one source sample.
            if num==1 and den==int(s['sample_rate']):exact={'duration_ts':int(s['duration_ts']),'time_base':s['time_base']}
        return {'duration_s':float(data['format']['duration']),'sample_rate':int(s['sample_rate']),'channels':int(s['channels']),'codec':s['codec_name']},exact
    def _decode(self,mode):
        channels=1 if mode=='mono' else 2
        cap=MAX_SECONDS*SR*4*channels
        raw=run_decoder(self.ffmpeg_argv(mode),120,cap)
        check(len(raw)>0 and len(raw)%(4*channels)==0,'DECODE_FRAME_ALIGNMENT')
        self.max_buffered_bytes=max(self.max_buffered_bytes,len(raw));self.counts['ffmpeg_'+mode]+=1
        return raw
    def _retain(self,key,arr):
        check(isinstance(arr,np.ndarray) and np.isfinite(arr).all(),'NONFINITE_FEATURE',key)
        check(self.retained_bytes+arr.nbytes<=self.budget,'RETAINED_BUDGET_EXCEEDED',{'key':key,'retained':self.retained_bytes,'needed':arr.nbytes,'budget':self.budget})
        # Keep C/F layout: floating-point reduction order depends on it.
        order='F' if arr.flags.f_contiguous and not arr.flags.c_contiguous else 'C'
        check(arr.flags.f_contiguous or arr.flags.c_contiguous,'UNSUPPORTED_LAYOUT',key)
        frozen=np.frombuffer(arr.tobytes(order=order),dtype=arr.dtype).reshape(arr.shape,order=order)
        check(not frozen.flags.writeable and frozen.tobytes(order=order)==arr.tobytes(order=order),'IMMUTABILITY_FAILED',key)
        self.retained_bytes+=frozen.nbytes;return frozen
    def mono(self):
        if self._y is None:
            raw=self._decode('mono');y=np.frombuffer(raw,dtype='<f4');n=len(y);cap=MAX_SECONDS*SR
            check(n>=SR//2,'DECODED_TOO_SHORT',n)
            check(n<=cap,'DECODED_DURATION_EXCEEDED',n)
            if n==cap:   # decode stopped exactly at the -t bound: accept only a provably complete decode
                e=self.stream_exact
                check(e is not None and e['duration_ts']<=MAX_SECONDS*int(e['time_base'].split('/')[1]),'DURATION_BOUNDARY_AMBIGUOUS',{'decoded_frames':n,'stream_exact':e})
            check(np.isfinite(y).all(),'NONFINITE_DECODE')
            self._y=self._retain('pcm',y);self.counts['mono_decode']+=1
        return self._y
    def stereo(self):
        check(self.meta['channels']==2,'STEREO_NOT_APPLICABLE',self.meta['channels'])
        if self._stereo is None:
            n=len(self.mono());raw=self._decode('stereo');a=np.frombuffer(raw,dtype='<f4')
            check(len(a)==2*n and n<=MAX_SECONDS*SR,'STEREO_FRAME_MISMATCH')
            check(len(a)>0 and len(a)%2==0 and np.isfinite(a).all(),'BAD_STEREO_AUDIO',len(a))
            check(self.retained_bytes+len(raw)<=self.budget,'RETAINED_BUDGET_EXCEEDED',{'key':'stereo_pcm','needed':len(raw),'budget':self.budget})
            self.retained_bytes+=len(raw);self._stereo=raw;self.counts['stereo_decode']+=1
        return self._stereo
    def finish(self):
        """Snapshot and decoder executables re-verified after every consumer is done."""
        self.snapshot.verify()
        check(sha_file(self.runtime.ffmpeg)==self.runtime.manifest['ffmpeg']['sha256'] and sha_file(self.runtime.ffprobe)==self.runtime.manifest['ffprobe']['sha256'],'DECODER_DRIFT')

class SharedFeatureContext:
    """One per-source feature set; consumers get read-only arrays. Everything is
    lazy: a replayed track (all stages REUSED) performs no decode at all."""
    def __init__(self,decode):
        self.decode=decode;self.meta=decode.meta;self.ffmpeg_version=decode.runtime.ffmpeg_version
        self.counts=collections.Counter();self._cache={}
    @property
    def y(self):return self.decode.mono()
    @property
    def retained_bytes(self):return self.decode.retained_bytes
    @property
    def budget(self):return self.decode.budget
    def spectrum(self):
        """|STFT| and its chroma, computed once per source (the producer computes them twice)."""
        if 'spectrum' not in self._cache:
            s=self.decode._retain('spectrum',np.abs(librosa.stft(self.y,n_fft=N_FFT,hop_length=HOP)))
            c=self.decode._retain('chroma',librosa.feature.chroma_stft(S=s**2,sr=SR,hop_length=HOP))
            self._cache['spectrum'],self._cache['chroma']=s,c
            self.counts['explicit_stft']+=1;self.counts['chroma']+=1
        return self._cache['spectrum'],self._cache['chroma']
    def onset(self):
        if 'onset' not in self._cache:
            self._cache['onset']=self.decode._retain('onset',librosa.onset.onset_strength(y=self.y,sr=SR,hop_length=HOP));self.counts['onset']+=1
        return self._cache['onset']
    def centroid(self):
        if 'centroid' not in self._cache:
            s,_=self.spectrum();self._cache['centroid']=self.decode._retain('centroid',librosa.feature.spectral_centroid(S=s,sr=SR)[0]);self.counts['centroid']+=1
        return self._cache['centroid']
