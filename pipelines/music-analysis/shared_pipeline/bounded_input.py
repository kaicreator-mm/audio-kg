"""Bounded source snapshot and complete PCM decode, no feature-library imports.
Decode to EOF, enforce byte cap rather than silently clipping with -t.
This does not authenticate complete compressed sources absent a trusted source pin.
"""
import hashlib,json,os,pathlib,signal,stat,subprocess,threading
from .input_integrity import validate_wav
from .contracts import SR,MIN_SECONDS,MAX_SECONDS,MAX_BYTES,RECIPE,Reject,check,sha_file,valid_hash,finite
P=pathlib.Path
CHUNK=1<<20

class SourceSnapshot:
    """Private, immutable copy of one source file; content is its only identity."""
    def __init__(self,src,workdir,expected_sha=None,max_bytes=MAX_BYTES):
        src=P(src);st=src.lstat()
        check(stat.S_ISREG(st.st_mode),'SOURCE_NOT_REGULAR',str(src))
        check(0<st.st_size<=max_bytes,'SOURCE_SIZE_OUT_OF_PROFILE',st.st_size)
        if expected_sha is not None:check(valid_hash(expected_sha),'EXPECTED_PIN_INVALID')
        self.src=src;self.src_stat=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
        workdir=P(workdir);tmp=workdir/'snapshot.part';h=hashlib.sha256();size=0
        with open(src,'rb') as fi,open(tmp,'xb') as fo:
            for chunk in iter(lambda:fi.read(CHUNK),b''):
                check(size+len(chunk)<=min(st.st_size,max_bytes),'SOURCE_SIZE_DRIFT_DURING_SNAPSHOT')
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

def probe_audio(snapshot,ffprobe):
    cmd=[ffprobe,'-v','error','-select_streams','a:0','-show_entries','stream=sample_rate,channels,codec_name,duration_ts,time_base:format=duration','-of','json',str(snapshot.path)]
    try:
        result=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        check(not result.stderr,'PROBE_ERROR_OUTPUT')
        out=result.stdout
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

def decode_pcm(snapshot,ffmpeg,meta,stream_exact,mode,recipe=RECIPE,max_seconds=MAX_SECONDS):
    check(mode in ('mono','stereo') and recipe==RECIPE,'DECODE_RECIPE_MISMATCH')
    check(finite(meta['duration_s']) and MIN_SECONDS<=meta['duration_s']<=max_seconds,'DURATION_OUT_OF_SCOPE')
    channels=1 if mode=='mono' else 2
    args=[ffmpeg,*recipe['ffmpeg_options'],'-i',snapshot.path,*recipe['input_options'],*recipe[mode],recipe['output']]
    raw=run_decoder(args,120,max_seconds*SR*4*channels)
    check(len(raw)>0 and len(raw)%(4*channels)==0,'DECODE_FRAME_ALIGNMENT')
    n=len(raw)//(4*channels)
    check(SR//2<=n<=max_seconds*SR,'DECODED_DURATION_OUT_OF_SCOPE',n)
    # Lossless sample-timed stream: compare to declared source frames with
    # at most one output frame of resampler rounding, not a duration heuristic.
    if stream_exact is not None and (meta['codec'].startswith('pcm_') or meta['codec']=='flac'):
        source_rate=meta['sample_rate'];source_frames=stream_exact['duration_ts']
        check(abs(n*source_rate-source_frames*SR)<=source_rate,'LOSSLESS_FRAME_COUNT_MISMATCH')
    if n==max_seconds*SR:
        check(stream_exact is not None and stream_exact['duration_ts']<=max_seconds*meta['sample_rate'],'DURATION_BOUNDARY_AMBIGUOUS')
    return raw
