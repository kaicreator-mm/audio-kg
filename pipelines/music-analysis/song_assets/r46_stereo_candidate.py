"""Selected E08 native stereo caller, private candidate transport.

No standalone real dispatch: the controller supplies a current independently
verified grant callback. The worker only creates staged, uncommitted output.
"""
import hashlib,json,os,pathlib,shutil,signal,subprocess,sys,tempfile,time
import numpy as np
import scipy
from scipy.io import wavfile

ROUTE='E08_LINKED_UNIFORM_GAIN'
MANIFEST='4b0951ccf74328e01fa25877680eacac762e31f4'
BASE='b9e7de938317a913fdcd771dcb20c0a062d27561'
PINS={'r46_mix_headroom.py':'4463d2a50f7324e18a39e0b4df138a3b17f58a51',
      'r44_candidates/p04_block_truepeak/block_truepeak.py':'088f1291e63979ef87e57ae0da2952ed604d0d13',
      '__init__.py':'a32c2fb9c0ebb5720e912e3675d78906f9560b59'}
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def require(ok,reason):
    if not ok:raise ValueError(reason)
def hold(reason):return dict(state='HOLD',reason=reason,execution_authority=False)
def runtime():
    ff=pathlib.Path(shutil.which('ffmpeg') or '/nonexistent')
    fp=pathlib.Path(shutil.which('ffprobe') or '/nonexistent')
    return dict(python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,
                decoder_sha256=sha(ff.read_bytes()),probe_sha256=sha(fp.read_bytes()),
                decoder=subprocess.check_output([str(ff),'-version'],timeout=5).decode().splitlines()[0])
def validate(r,raw,manifest):
    require(type(r) is dict and set(r)=={'scope','base','source','route','intent','gain_db','ceiling_db','max_cut_db','editable','protected','original_protected','control','rollback','budget','runtime','authority'},'RECIPE_FIELDS')
    require(r['base']==BASE and r['route']==ROUTE and r['intent']=='HEADROOM_ONLY','ROUTE')
    s=r['source'];n=s['frames'];rate=s['rate']
    require(type(rate) is int and rate in (44100,48000) and s['channels']==2 and type(n) is int and rate<=n<=300*rate and len(raw)<=64*1024**2 and sha(raw)==s['sha256'],'SOURCE_PIN')
    require(r['editable']==[[0,n]] and r['protected']==[] and r['original_protected']==[[0,n]] and r['control']==s['pcm_sha256'] and r['rollback']=='ORIGINAL_IMMUTABLE','SUPPORT')
    require(r['ceiling_db']==-1 and r['max_cut_db']==3 and type(r['gain_db']) in (float,int) and np.isfinite(r['gain_db']) and -3<=r['gain_db']<0,'GAIN_BUDGET')
    b=r['budget'];require(type(b) is dict and b.get('candidates')==1 and type(b.get('max_seconds')) is int and 1<=b['max_seconds']<=120,'TIME_BUDGET')
    if r['scope']=='PRIVATE_RESEARCH_DERIVATIVE':
        require(type(manifest) is bytes and blob(manifest)==MANIFEST,'MANIFEST_PIN')
        m=json.loads(manifest);entries=[v for v in m['sources'] if v['id']==s.get('id')]
        require(len(entries)==1 and s.get('id') in ('MM01','MM02'),'SOURCE_NOT_ADMITTED')
        v=entries[0]
        require(all(s.get(k)==v[k] for k in ('sha256','pcm_sha256','clock_id','frames','rate','channels','role','rights')) and v['candidate_route']==ROUTE and v['proposed_derivative_editable']==r['editable'] and v['original_protected']==r['original_protected'] and v['derivative_protected']==r['protected'] and abs(r['gain_db']-v['suggested_gain_db'])<=1e-6,'SOURCE_SCOPE')
        require(r['runtime'].get('decoder_sha256')=='e8a8d46f5225f3062cec7c07fb145d58ae73c603cb740dcd5bad34bfb54e455a' and r['runtime'].get('probe_sha256')=='cefc5f81c0b18429cdbf8fa5a89e1e9c759235e10f93f9b329ff1b2fdff26f46','SOURCE_DECODER_PIN')
        a=r['authority']
        require(type(a) is dict and a.get('u00_review')=='535/7681304576' and a.get('e08_review')=='532/7681308475' and a.get('manifest_blob')==MANIFEST and all(type(a.get(k)) is str and a[k] for k in ('caller_review','current_claim','native_dependency_receipt','controller_ref')),'REVIEW_BINDING')
    else:
        require(r['scope']=='GENERATED_STEREO_FIXTURE' and s.get('rights')=='OPERATOR_GENERATED_FIXTURE_ONLY' and s.get('id')=='GENERATED_STEREO_FIXTURE' and r['authority']=={'scope':'GENERATED_FIXTURE_TEST'},'SCOPE')
    return s
def _lufs(x,rate):
    ff=shutil.which('ffmpeg')
    p=subprocess.run([ff,'-hide_banner','-nostdin','-nostats','-threads','1','-f','f32le','-ar',str(rate),'-ac','2','-i','pipe:0','-af','ebur128=peak=true:framelog=verbose','-f','null','-'],input=x.tobytes(),capture_output=True,check=True,timeout=90)
    import re
    m=re.findall(r'Integrated loudness:\s*\n\s*I:\s*(-?\d+(?:\.\d+)?)\s*LUFS',p.stderr.decode().rsplit('Summary:',1)[-1])
    require(len(m)==1,'LOUDNESS_UNMEASURABLE')
    return float(m[0])
def _worker(stage):
    # Internal staging only. No committed marker or final destination here.
    stage=pathlib.Path(stage);r=json.loads((stage/'recipe.json').read_text());s=r['source'];rate=s['rate'];n=s['frames']
    require(runtime()==r['runtime'] and np.__version__=='2.3.5' and scipy.__version__=='1.17.0','RUNTIME_PIN')
    import importlib.util
    spec=importlib.util.find_spec('music_algorithms')
    root=pathlib.Path(spec.origin).parent
    for name,h in PINS.items():require(blob((root/name).read_bytes())==h,'IMPLEMENTATION_PIN')
    from music_algorithms.r46_mix_headroom import propose,measure
    source=stage/'source.audio';require(sha(source.read_bytes())==s['sha256'],'SOURCE_PIN')
    ff=shutil.which('ffmpeg');fp=shutil.which('ffprobe')
    meta=json.loads(subprocess.check_output([fp,'-v','error','-select_streams','a:0','-show_streams','-of','json',str(source)],timeout=30))
    streams=meta['streams'];require(len(streams)==1 and int(streams[0]['sample_rate'])==rate and streams[0]['channels']==2,'NATIVE_GEOMETRY')
    pcm=subprocess.check_output([ff,'-nostdin','-v','error','-xerror','-threads','1','-i',str(source),'-map','0:a:0','-c:a','pcm_f32le','-threads','1','-f','f32le','pipe:1'],timeout=90)
    require(len(pcm)==n*8 and sha(pcm)==s['pcm_sha256'],'PCM_PIN')
    clock=sha(canon(dict(source_sha256=s['sha256'],pcm_sha256=s['pcm_sha256'],rate=rate,channels=2,frames=n,decoder=r['runtime']['decoder'],format='f32le',no_resampling=True)))
    require(clock==s['clock_id'],'CLOCK_PIN')
    x=np.frombuffer(pcm,dtype='<f4').reshape(n,2)
    p=propose(x,rate=rate,clock_id=clock,expected_pcm_sha256=s['pcm_sha256'],ceiling_db=-1,max_cut_db=3,protected=(),read_only=True)
    require(p['state']=='PROPOSAL' and abs(p['gain_db']-r['gain_db'])<=1e-6,'SEALED_GAIN_MISMATCH')
    # Same accepted common scalar, not a generated-only route flag.
    g=10**(r['gain_db']/20);y=(x.astype(float)*g).astype('<f4')
    require(np.isfinite(y).all() and y.shape==x.shape and np.max(np.abs(y))<=1 and np.array_equal(np.signbit(x),np.signbit(y)),'OUTPUT_GEOMETRY')
    wav=stage/'candidate.wav';wavfile.write(wav,rate,y)
    actual_rate,z=wavfile.read(wav)
    require(actual_rate==rate and z.dtype==np.dtype('<f4') and z.shape==x.shape and z.tobytes()==y.tobytes(),'WAV_READBACK')
    m=measure(z,rate);require(m['conservative_peak_db'] is not None and m['conservative_peak_db']<=-1,'OUTPUT_PEAK')
    # Common scalar matched control: compare final file to independently calculated source relation.
    residual=0.;ss=0.;zz=0.;cross=0.;cross_y=0.;l=0.;rr=0.;ly=0.;ry=0.
    for a in range(0,n,65536):
        u=x[a:a+65536].astype(float);v=z[a:a+65536].astype(float)
        residual=max(residual,float(np.max(np.abs(v/g-u))))
        ss+=float(np.sum(u*u));zz+=float(np.sum(v*v))
        cross+=float(u[:,0]@u[:,1]);cross_y+=float(v[:,0]@v[:,1])
        l+=float(u[:,0]@u[:,0]);rr+=float(u[:,1]@u[:,1])
        ly+=float(v[:,0]@v[:,0]);ry+=float(v[:,1]@v[:,1])
    require(min(ss,zz,l,rr,ly,ry)>0,'CONTROL_UNMEASURABLE')
    rho=cross/np.sqrt(l*rr);rho_y=cross_y/np.sqrt(ly*ry)
    energy=10*np.log10(zz/ss)
    before=_lufs(x,rate);after=_lufs(z,rate)
    require(residual<=2e-7 and abs(energy-r['gain_db'])<=1e-5 and abs(rho-rho_y)<=1e-6 and abs(after-before-r['gain_db'])<=.25,'MATCHED_CONTROL')
    require(sha(source.read_bytes())==s['sha256'] and sha(x.tobytes())==s['pcm_sha256'],'SOURCE_DRIFT')
    return dict(state='STAGED',source_sha256=s['sha256'],pcm_sha256=s['pcm_sha256'],clock_id=clock,output_pcm_sha256=sha(z.tobytes()),wav_sha256=sha(wav.read_bytes()),rate=rate,frames=n,channels=2,gain_db=r['gain_db'],input_peak=p['measurement']['conservative_peak_db'],output_peak=m['conservative_peak_db'],input_lufs=before,output_lufs=after,energy_delta_db=float(energy),matched_control_max_residual=residual,stereo_correlation_delta=float(rho_y-rho),quality='NOT_ASSESSED',execution_authority=False)
def execute_candidate(source_path,recipe,recipe_sha256,destination,*,manifest=None,authorize=None,cancel=lambda:False):
    """authorize(pin, recipe, phase) is the independent controller boundary.
    For real use this must be a trusted external current grant validator, never
    a generated test callback or the recipe itself. Not a self-authorizing CLI.
    """
    start=time.monotonic();dest=pathlib.Path(destination);owned=False
    try:
        require(sha(canon(recipe))==recipe_sha256,'RECIPE_PIN')
        source=pathlib.Path(source_path);require(source.is_file() and 0<source.stat().st_size<=64*1024**2,'SOURCE_FILE')
        raw=source.read_bytes();s=validate(recipe,raw,manifest)
        require(dest.parent.is_dir() and not dest.parent.is_symlink() and not dest.exists() and not dest.is_symlink(),'OUTPUT_EXISTS_OR_PARENT')
        deadline=start+recipe['budget']['max_seconds']
        def live(phase):
            require(not cancel(),'CANCELLED')
            require(time.monotonic()<deadline,'TIME_BUDGET')
            require(callable(authorize) and authorize(recipe_sha256,json.loads(canon(recipe)),phase) is True,'EXTERNAL_GRANT')
            require(time.monotonic()<deadline,'TIME_BUDGET')
        live('BEFORE_STAGE')
        with tempfile.TemporaryDirectory(prefix='.akg-stage-',dir=dest.parent) as td:
            stage=pathlib.Path(td);(stage/'source.audio').write_bytes(raw);(stage/'recipe.json').write_bytes(canon(recipe))
            with (stage/'worker.log').open('wb') as log:
                child=subprocess.Popen([sys.executable,'-m','song_assets.r46_stereo_candidate','worker',td],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    while child.poll() is None:
                        require(not cancel(),'CANCELLED');require(time.monotonic()<deadline,'TIME_BUDGET')
                        time.sleep(.025)
                finally:
                    if child.poll() is None:
                        os.killpg(child.pid,signal.SIGKILL);child.wait()
            require(child.returncode==0,'WORKER_REFUSED:'+ (stage/'worker.log').read_text()[-1000:].strip())
            q=json.loads((stage/'worker.log').read_text());require(q['state']=='STAGED','WORKER_RESULT')
            wav=stage/'candidate.wav';require(sha(wav.read_bytes())==q['wav_sha256'] and q['source_sha256']==s['sha256'] and q['pcm_sha256']==s['pcm_sha256'] and q['clock_id']==s['clock_id'],'STAGE_BINDING')
            require(sha(source.read_bytes())==s['sha256'],'SOURCE_DRIFT')
            live('BEFORE_COMMIT')
            dest.mkdir(mode=0o700,exist_ok=False);owned=True
            os.replace(wav,dest/'candidate.wav')
            with (dest/'candidate.wav').open('rb') as fd:os.fsync(fd.fileno())
            rate,z=wavfile.read(dest/'candidate.wav')
            require(rate==s['rate'] and z.shape==(s['frames'],2) and z.dtype==np.dtype('<f4') and sha(z.tobytes())==q['output_pcm_sha256'] and sha((dest/'candidate.wav').read_bytes())==q['wav_sha256'],'COMMIT_READBACK')
            q.update(state='COMMITTED_PRIVATE_CANDIDATE',recipe_sha256=recipe_sha256,scope=recipe['scope'],elapsed_seconds=time.monotonic()-start,formal_adoption=False)
            with (dest/'.receipt.pending').open('xb') as out:
                out.write(canon(q)+b'\n');out.flush();os.fsync(out.fileno())
            live('PUBLISH_MARKER')
            require(sha(source.read_bytes())==s['sha256'],'SOURCE_DRIFT')
            require(time.monotonic()<deadline,'TIME_BUDGET')
            os.replace(dest/'.receipt.pending',dest/'COMMITTED.json')
            return q
    except (ValueError,TypeError,KeyError,IndexError,OSError,subprocess.SubprocessError) as exc:
        if owned:shutil.rmtree(dest)
        return hold(str(exc))
    except BaseException:
        if owned:shutil.rmtree(dest)
        raise

if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1]!='worker':sys.exit(2)
    try:print(canon(_worker(sys.argv[2])).decode())
    except Exception as exc:print(canon(hold(str(exc))).decode());sys.exit(2)
