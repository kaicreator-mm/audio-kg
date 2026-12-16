"""R49 staged E/R caller candidate; requires reviewed actual route and live grant.
No grant issuer, source-rights inference or editable-map construction here.
"""
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from .r49_candidate_gate import live_preflight, need, seal, validate_output, RESIDUAL_ROUTES, residual_expected


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def runtime_descriptor():
    import numpy as np
    import scipy
    tools={}
    for name,path in [('python',sys.executable),('ffmpeg',shutil.which('ffmpeg')),('ffprobe',shutil.which('ffprobe')),('gh',shutil.which('gh'))]:
        if path is None:
            tools[name]=None
        else:
            p=pathlib.Path(path).resolve(strict=True)
            with p.open('rb') as f:tools[name]=dict(path=str(p),sha256=hashlib.file_digest(f,'sha256').hexdigest())
    return dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,tools=tools)


def require_runtime(recipe):
    runtime=runtime_descriptor()
    need(all(runtime['tools'].values()) and seal(runtime)==recipe['runtime_pin'],'RUNTIME_PIN')
    return runtime


def live(recipe,pin):
    q=live_preflight(recipe,pin)
    need(q.get('state')=='PREFLIGHT_ELIGIBLE','LIVE:'+str(q.get('reason','HOLD')))


def decode(source,recipe,runtime):
    import numpy as np
    s=recipe['source'];rate=s['rate'];n=s['frames']
    need(sha(source.read_bytes())==s['source_sha256'],'RAW_SOURCE_PIN')
    fp=runtime['tools']['ffprobe']['path'];ff=runtime['tools']['ffmpeg']['path']
    m=json.loads(subprocess.check_output([fp,'-v','error','-show_streams','-of','json',str(source)],timeout=20))
    streams=[v for v in m['streams'] if v.get('codec_type')=='audio']
    need(len(streams)==1 and int(streams[0]['sample_rate'])==rate and streams[0]['channels']==2 and s['stream']=='a:0','NATIVE_GEOMETRY')
    pcm=subprocess.check_output([ff,'-nostdin','-v','error','-xerror','-threads','1','-i',str(source),'-map','0:a:0','-c:a','pcm_f32le','-threads','1','-f','f32le','pipe:1'],timeout=90)
    need(len(pcm)==n*8 and sha(pcm)==s['pcm_sha256'],'PCM_PIN')
    need(s['clock_id']==seal({k:v for k,v in s.items() if k!='clock_id'}),'CLOCK_PIN')
    x=np.frombuffer(pcm,dtype='<f4').reshape(n,2)
    need(np.isfinite(x).all() and np.max(np.abs(x))<=2,'PCM_RANGE')
    return x


def render_pcm(x,recipe):
    """Internal DSP kernel; caller must have completed live/actual protection checks."""
    import numpy as np
    from music_algorithms.r49_native_peak import _envelope,_regions,_merge,_covered,_meter,HALO
    s=recipe['source'];n=s['frames'];arm=recipe['arm']
    if arm=='E':
        need(recipe['footprint']==[[0,n]] and recipe['gain_db']==-3,'SCALAR_POLICY')
        return (x.astype(float)*10**(-3/20)).astype('<f4')
    if arm=='R' and recipe.get('route') in RESIDUAL_ROUTES:
        return residual_expected(x,recipe)[1]
    need(arm=='R','ARM');cap=10**(recipe['ceiling_db']/20)
    need(max(_meter(x),float(np.max(np.abs(x))))>cap,'NO_CHANGE')
    gain=_envelope(x,s['rate'],cap);support=_regions(gain<1.)
    footprint=_merge([[max(0,a-HALO),min(n,b+HALO)] for a,b in support])
    need(bool(support) and float(-20*np.log10(gain.min()))<=recipe['max_cut_db'],'GAIN_BUDGET')
    need(footprint==recipe['footprint'] and _covered(footprint,_merge(recipe['map']['editable'])),'FOOTPRINT_DRIFT_OR_PROTECTED')
    return (x*gain[:,None]).astype('<f4')


def fsync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def write_exclusive(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())


def run_record(stage,recipe):
    dest=pathlib.Path(recipe['destination']);run=recipe['run_id']
    need(re.fullmatch('[0-9a-f]{64}',run) is not None,'RUN_ID')
    need(stage.is_absolute() and stage.resolve()==stage and stage.parent==dest.parent and stage.name.startswith('.r49-stage-'),'STAGE_DIRECTORY')
    st=stage.stat();need(stage.is_dir() and st.st_uid==os.getuid() and st.st_mode&0o777==0o700,'STAGE_DIRECTORY')
    return canonical(dict(recipe_sha256=seal(recipe),destination=str(dest),run_id=run,stage=str(stage),stage_device=st.st_dev,stage_inode=st.st_ino))


def readback(wav,receipt,recipe):
    import numpy as np
    from scipy.io import wavfile
    rate,z=wavfile.read(wav);s=recipe['source']
    need(rate==s['rate'] and z.shape==(s['frames'],2) and z.dtype==np.dtype('<f4') and sha(z.tobytes())==receipt['output_pcm_sha256'] and sha(wav.read_bytes())==receipt['wav_sha256'],'WAV_READBACK')


def stage_worker(stage):
    from scipy.io import wavfile
    recipe=json.loads((stage/'recipe.json').read_bytes());pin=seal(recipe)
    live(recipe,pin);runtime=require_runtime(recipe)
    dest=pathlib.Path(recipe['destination']);lock=dest.parent/('.r49-attempt-'+recipe['run_id'])
    record=run_record(stage,recipe)
    need(lock.read_bytes()==record,'ATTEMPT_STAGE_BINDING')
    # The worker marker survives stage cleanup and is exclusive for this run.
    write_exclusive(dest.parent/('.r49-worker-attempt-'+recipe['run_id']),record);fsync_dir(dest.parent)
    x=decode(stage/'source.audio',recipe,runtime)
    live(recipe,pin);y=render_pcm(x,recipe)
    result=validate_output(x,y,recipe['source']['rate'],recipe)
    need(result['state']=='VALIDATED_IN_MEMORY','OUTPUT:'+str(result.get('reason','HOLD')))
    wav=stage/'candidate.wav';wavfile.write(wav,recipe['source']['rate'],y)
    q=dict(result,state='STAGED',recipe_sha256=pin,run_id=recipe['run_id'],source=recipe['source'],wav_sha256=sha(wav.read_bytes()))
    readback(wav,q,recipe)
    need(sha((stage/'source.audio').read_bytes())==recipe['source']['source_sha256'],'SOURCE_DRIFT')
    return q


def run_worker(stage,seconds):
    p=subprocess.Popen([sys.executable,'-m','song_assets.r49_staged_candidate','worker',str(stage)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:out,err=p.communicate(timeout=seconds)
    except BaseException:
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        p.communicate();raise
    need(p.returncode==0,'WORKER_REFUSED:'+out.decode('utf-8','replace')[-500:])
    return json.loads(out)


def publish(stage,dest,recipe,q,check):
    """Marker-based commit, rollback of owned directory only. No overwrite."""
    need(q['state']=='STAGED' and q['recipe_sha256']==seal(recipe) and q['run_id']==recipe['run_id'] and q['source']==recipe['source'],'STAGE_BINDING')
    wav=stage/'candidate.wav';readback(wav,q,recipe);check()
    dest.mkdir(mode=0o700,exist_ok=False)
    try:
        os.replace(wav,dest/'candidate.wav');os.chmod(dest/'candidate.wav',0o600)
        with (dest/'candidate.wav').open('rb') as f:os.fsync(f.fileno())
        readback(dest/'candidate.wav',q,recipe)
        result=dict(q,state='COMMITTED_PRIVATE_CANDIDATE',formal_adoption=False,execution_authority=False)
        write_exclusive(dest/'.receipt.pending',canonical(result));fsync_dir(dest)
        check();os.replace(dest/'.receipt.pending',dest/'COMMITTED.json');fsync_dir(dest);fsync_dir(dest.parent)
        return result
    except BaseException:
        shutil.rmtree(dest);fsync_dir(dest.parent);raise


def execute_candidate(source_path,recipe,recipe_pin):
    """Actual live caller candidate; no injectable live-authority callback."""
    start=time.monotonic()
    try:
        need(seal(recipe)==recipe_pin,'RECIPE_PIN');live(recipe,recipe_pin)
        # No source or output path is opened before the live gate.
        need(re.fullmatch('[0-9a-f]{64}',recipe['run_id']) is not None,'RUN_ID')
        need(recipe['budget']==dict(candidates=1,max_seconds=120,gpu_bytes=0),'BUDGET')
        deadline=start+120;runtime=require_runtime(recipe)
        source=pathlib.Path(source_path);dest=pathlib.Path(recipe['destination'])
        need(source.is_file() and not source.is_symlink() and 0<source.stat().st_size<=64*1024**2,'SOURCE_FILE')
        need(dest.is_absolute() and dest.resolve()==dest and dest.parent.is_dir() and dest.parent.stat().st_uid==os.getuid() and dest.parent.stat().st_mode&0o777==0o700 and not dest.exists() and not dest.is_symlink(),'DESTINATION')
        raw=source.read_bytes();need(sha(raw)==recipe['source']['source_sha256'],'RAW_SOURCE_PIN')
        def check():
            need(time.monotonic()<deadline,'TIME_BUDGET');live(recipe,recipe_pin)
            need(sha(source.read_bytes())==recipe['source']['source_sha256'] and require_runtime(recipe)==runtime,'SOURCE_OR_RUNTIME_DRIFT')
            need(time.monotonic()<deadline,'TIME_BUDGET')
        check();lock=dest.parent/('.r49-attempt-'+recipe['run_id'])
        with tempfile.TemporaryDirectory(prefix='.r49-stage-',dir=dest.parent) as td:
            stage=pathlib.Path(td)
            write_exclusive(lock,run_record(stage,recipe));fsync_dir(dest.parent)
            write_exclusive(stage/'source.audio',raw);write_exclusive(stage/'recipe.json',canonical(recipe))
            left=deadline-time.monotonic();need(left>0,'TIME_BUDGET')
            q=run_worker(stage,left);return publish(stage,dest,recipe,q,check)
    except (ValueError,TypeError,KeyError,IndexError,OSError,subprocess.SubprocessError) as e:
        return dict(state='HOLD',reason=str(e),execution_authority=False)


if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1]!='worker':sys.exit(2)
    try:print(canonical(stage_worker(pathlib.Path(sys.argv[2]))).decode())
    except Exception as e:print(canonical(dict(state='HOLD',reason=str(e),execution_authority=False)).decode());sys.exit(2)
