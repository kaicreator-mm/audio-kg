"""R4.8 G2 selected E08/E10 adapter, C01 fixed and C02 adaptive common attenuation.

Retains E10 staged worker/transaction, E08 measurement, C00 reconciliation.
Real dispatch requires authenticated current GH readback at each phase and a
controller-consumed one-shot IN_FLIGHT grant. No legacy grant reuse or fixture
callback on the real path. Full-span unknown protection is NOT made editable.
"""
import hashlib,json,math,os,pathlib,shutil,signal,subprocess,sys,tempfile,time
import numpy as np
import scipy
from scipy.io import wavfile
from .r46_stereo_candidate import ROUTE,PINS,sha,canon,blob,require,hold,runtime,_lufs
from .r48_protection import reconcile,seal,source_check

SCOPE='PRIVATE_DETERMINISTIC_NON_ML_DSP_TEST_MEDIA_ONLY'
REPO='repos/kaicreator-mm/audio-kg'
CONTROL='control/audio-kg-admission'
VERSION='version/v0.2.0-r4.6'
LEDGER='docs/architecture/v020/v02/r4.6/implementation/CONTROLLER-AUTHORITY.json'
DEPS={568,569,570}
TASKS={'E':571,'R':572}

def adaptive_gain(peak):
    """E08 minimum common attenuation; retain 0.2 dB measurement margin."""
    require(type(peak) in (float,int) and math.isfinite(peak),'PEAK_UNMEASURABLE')
    if peak<=-1.1:return 0.
    cut=peak+1.2
    require(0<cut<=3,'GAIN_BUDGET')
    return -cut

def policy_check(r):
    require(r['arm'] in TASKS and r['ceiling_db']==-1 and r['rollback']=='ORIGINAL_IMMUTABLE','GAIN_POLICY')
    gain=r['gain_db']
    require(type(gain) in (float,int) and math.isfinite(gain) and -3<=gain<0,'GAIN_BUDGET')
    if r['arm']=='E':require(gain==-3,'FIXED_BASELINE_POLICY')
CODE_PATHS={'adapter':'song_assets/r48_stereo_candidate.py',
            'legacy':'song_assets/r46_stereo_candidate.py',
            'protection':'song_assets/r48_protection.py',
            'route':'music_algorithms/r46_mix_headroom.py',
            'meter':'music_algorithms/r44_candidates/p04_block_truepeak/block_truepeak.py',
            'algorithm_init':'music_algorithms/__init__.py'}

def code_pins():
    root=pathlib.Path(__file__).resolve().parent.parent
    return {k:blob((root/v).read_bytes()) for k,v in CODE_PATHS.items()}

def validate(r,raw):
    require(type(r) is dict and set(r)==set('scope source technical_clock route arm gain_db ceiling_db map_sha256 b01_pin b02_pin budget runtime authority rollback'.split()),'RECIPE_FIELDS')
    require(r['scope']==SCOPE and r['route']==ROUTE and r['arm'] in TASKS,'ROUTE_SCOPE')
    s=r['source'];n=source_check(s)
    run=r['authority']['run_id'];require(type(run) is str and len(run)==64 and all(c in '0123456789abcdef' for c in run),'RUN_ID')
    require(s['rate']==44100 and s['channels']==2 and s['rate']<=n<=300*s['rate'] and 0<len(raw)<=64*1024**2 and sha(raw)==s['source_sha256'],'SOURCE_PIN')
    policy_check(r)
    require(r['budget']=={'candidates':1,'max_seconds':120,'gpu_bytes':0},'BUDGET')
    require(r['runtime']==runtime() and r['runtime']['decoder_sha256']=='e8a8d46f5225f3062cec7c07fb145d58ae73c603cb740dcd5bad34bfb54e455a' and r['runtime']['probe_sha256']=='cefc5f81c0b18429cdbf8fa5a89e1e9c759235e10f93f9b329ff1b2fdff26f46','RUNTIME_PIN')
    require(r['runtime']['numpy']=='2.3.5' and r['runtime']['scipy']=='1.17.0','RUNTIME_PIN')
    return s

def fetch_live(max_seconds=20,*,arm='E'):
    task=TASKS[arm]
    start=time.monotonic()
    def get(path,raw=False):
        left=max_seconds-(time.monotonic()-start)
        require(left>0,'GRANT_QUERY_TIMEOUT')
        data=subprocess.check_output(['gh','api',path]+(['-H','Accept: application/vnd.github.raw+json'] if raw else []),timeout=left)
        return data if raw else json.loads(data)
    def refs():
        return {k:get(REPO+'/git/ref/heads/'+b)['object']['sha'] for k,b in [('control',CONTROL),('version',VERSION)]}
    p=refs()
    raw=get(REPO+'/contents/'+LEDGER+'?ref='+p['control'],True)
    meta=get(REPO+'/contents/'+LEDGER+'?ref='+p['control'])
    require(blob(raw)==meta['sha'],'LEDGER_BLOB')
    deps=get(REPO+'/issues/'+str(task)+'/dependencies/blocked_by?per_page=100')
    require(len(deps)<100 and {v['number'] for v in deps}==DEPS and all(v['state']=='closed' for v in deps),'NATIVE_DEPENDENCIES')
    for v in deps:
        rev=get(REPO+'/issues/'+str(v['number'])+'/dependencies/blocking?per_page=100')
        require(len(rev)<100 and task in {q['number'] for q in rev},'NATIVE_REVERSE')
    require(get(REPO+'/issues/'+str(task))['state']=='open','TASK_NOT_OPEN')
    adapter=get(REPO+'/contents/pipelines/music-analysis/'+CODE_PATHS['adapter']+'?ref='+p['version'])
    require(adapter['sha']==code_pins()['adapter'],'CURRENT_ADAPTER_PIN')
    require(refs()==p,'LIVE_REF_DRIFT')
    return dict(p,ledger=json.loads(raw),native_ready=True,task=task)

def verify(snap,r,pin,destination,phase,now,loaded):
    """Pure guard; live runner always fetches independently from authenticated gh."""
    try:
        require(phase in ('BEFORE_STAGE','BEFORE_COMMIT','PUBLISH_MARKER') and sha(canon(r))==pin,'RECIPE_PIN')
        a=snap['ledger'];p=a['r48_selected_batch_policy'];auth=r['authority'];src=r['source'];n=source_check(src)
        require(snap['native_ready'] is True and a['generation']==2 and a['state']=='ACTIVE' and a['dispatch_enabled'] is True,'CONTROLLER_NATIVE')
        require(p['owner']=='563/7741703855' and p['state']=='OWNER_AUTHORIZED_BOUNDED_ADAPTATION' and p['scope']==SCOPE and p['route']==ROUTE and r['scope']==SCOPE and r['route']==ROUTE and r['arm'] in TASKS,'BATCH_SCOPE')
        policy_check(r)
        require(r['budget']=={'candidates':1,'max_seconds':120,'gpu_bytes':0},'BUDGET')
        arm=r['arm'];task=TASKS[arm]
        require(snap.get('task',571)==task,'NATIVE_TASK_BINDING')
        fam=auth['family'];key=fam+'-'+arm
        require(any(x['family']==fam and x['raw']==src['source_sha256'] and x['pcm']==src['pcm_sha256'] for x in p['sources']),'ROSTER')
        roster=next(x for x in a['g_first_dev_roster']['slots'] if x['family']==fam)
        require(roster['g_raw_sha256']==src['source_sha256'] and roster['g_pcm_sha256']==src['pcm_sha256'] and roster['g_clock']==r['technical_clock'] and roster['frames']==n,'SOURCE_CLOCK')
        b=next(x for x in a['g_first_b01_observations']['rows'] if x['slot']==fam+'-G')
        c=next(x for x in a['g_first_b02_protection']['rows'] if x['slot']==fam+'-G')
        q=reconcile(src,b['protection_contribution'],c['protection_contribution'],b01_pin=r['b01_pin'],b02_pin=r['b02_pin'])
        require(r['b01_pin']==b['protection_sha256'] and r['b02_pin']==c['b02_pin'] and q['map_sha256']==r['map_sha256']==c['map_sha256'] and q['protected']==[[0,n]] and q['editable']==[],'MAP_BINDING')
        if arm=='R':
            e=p['grants'][fam+'-E']; prior=e['outcome']
            require(e['state']=='CONSUMED' and e['remaining_candidates']==0 and prior['state']=='COMMITTED_PRIVATE_CANDIDATE' and prior['source_sha256']==src['source_sha256'] and prior['pcm_sha256']==src['pcm_sha256'] and prior['protection_map_sha256']==q['map_sha256'],'MATCHED_E_CONTROL')
            baseline=next(x for x in a['g_first_c01_baseline']['results'] if x['family']==fam)
            require(a['g_first_c01_baseline']['state']=='ACCEPT_SCOPED_ACTUAL_FIVE_E_BASELINES' and baseline['outcome']==prior and abs(adaptive_gain(prior['input_peak'])-r['gain_db'])<=1e-8,'ADAPTIVE_GAIN_PIN')
        g=p['grants'][key]
        require(g['state']=='IN_FLIGHT' and g['remaining_candidates']==1 and g['expires_unix']>now and g['recipe_sha256']==pin and g['destination']==str(destination) and g['claim']==auth['claim'] and g['run_id']==auth['run_id'] and g['authorization_base_ref']==auth['controller_ref'] and g['version_head']==snap['version'] and g['code_pins']==loaded and g['runtime_sha256']==sha(canon(r['runtime'])),'CURRENT_GRANT')
        require(loaded['legacy']=='145f4958d151af6f7f03e301436e52a77fcc4b92' and loaded['route']=='4463d2a50f7324e18a39e0b4df138a3b17f58a51' and loaded['protection']=='8ded22e8abacb6f8001b739a8bd90b1696c83040' and loaded['meter']=='088f1291e63979ef87e57ae0da2952ed604d0d13' and loaded['algorithm_init']=='a32c2fb9c0ebb5720e912e3675d78906f9560b59','INHERITED_CODE')
        require(len([x for x in a['concurrency']['pending_claims'] if x['task']==task and x['claim']==auth['claim'] and x['state']=='RESERVED'])==1,'CURRENT_CLAIM')
        if fam!='R48-DEV-05':
            pilot=p['grants'].get('R48-DEV-05-'+arm,{})
            require(pilot.get('state')=='CONSUMED' and pilot.get('outcome',{}).get('state')=='COMMITTED_PRIVATE_CANDIDATE','G05_FIRST')
        return True
    except (ValueError,KeyError,TypeError,StopIteration,IndexError):return False

def authorize_live(pin,r,phase,destination):
    try:return verify(fetch_live(arm=r['arm']),r,pin,destination,phase,time.time(),code_pins())
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError):return False

def _worker(stage):
    # Internal staging only. No committed marker or final destination here.
    stage=pathlib.Path(stage);r=json.loads((stage/'recipe.json').read_text());s=r['source'];rate=s['rate'];n=s['frames']
    require(runtime()==r['runtime'] and np.__version__=='2.3.5' and scipy.__version__=='1.17.0','RUNTIME_PIN')
    import importlib.util
    spec=importlib.util.find_spec('music_algorithms')
    root=pathlib.Path(spec.origin).parent
    for name,h in PINS.items():require(blob((root/name).read_bytes())==h,'IMPLEMENTATION_PIN')
    from music_algorithms.r46_mix_headroom import propose,measure
    source=stage/'source.audio';require(sha(source.read_bytes())==s['source_sha256'],'SOURCE_PIN')
    ff=shutil.which('ffmpeg');fp=shutil.which('ffprobe')
    meta=json.loads(subprocess.check_output([fp,'-v','error','-select_streams','a:0','-show_streams','-of','json',str(source)],timeout=30))
    streams=meta['streams'];require(len(streams)==1 and int(streams[0]['sample_rate'])==rate and streams[0]['channels']==2,'NATIVE_GEOMETRY')
    pcm=subprocess.check_output([ff,'-nostdin','-v','error','-xerror','-threads','1','-i',str(source),'-map','0:a:0','-c:a','pcm_f32le','-threads','1','-f','f32le','pipe:1'],timeout=90)
    require(len(pcm)==n*8 and sha(pcm)==s['pcm_sha256'],'PCM_PIN')
    clock=sha(canon(dict(source_sha256=s['source_sha256'],pcm_sha256=s['pcm_sha256'],stream='a:0',rate=rate,channels=2,frames=n,decoder=r['runtime']['decoder'],format='f32le',no_resampling=True)))
    require(clock==r['technical_clock'],'CLOCK_PIN')
    x=np.frombuffer(pcm,dtype='<f4').reshape(n,2)
    # Both arms preserve the full protected map. R recomputes the exact
    # measured gain; no silent fallback, local edit, or boost.
    inp=measure(x,rate)
    policy_check(r)
    peak=inp['conservative_peak_db']
    require(peak is not None,'NO_CHANGE')
    if r['arm']=='R':
        gain=adaptive_gain(peak)
        require(gain<0,'NO_CHANGE')
        require(abs(gain-r['gain_db'])<=1e-8,'ADAPTIVE_GAIN_DRIFT')
    else:require(peak>-1,'NO_CHANGE')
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
    require(sha(source.read_bytes())==s['source_sha256'] and sha(x.tobytes())==s['pcm_sha256'],'SOURCE_DRIFT')
    return dict(state='STAGED',arm=r['arm'],decision='G_SELF_REFERENCE_E08_MINIMUM_ATTENUATION' if r['arm']=='R' else 'FIXED_BASELINE',source_sha256=s['source_sha256'],pcm_sha256=s['pcm_sha256'],clock_id=clock,output_pcm_sha256=sha(z.tobytes()),wav_sha256=sha(wav.read_bytes()),rate=rate,frames=n,channels=2,gain_db=r['gain_db'],input_peak=inp['conservative_peak_db'],output_peak=m['conservative_peak_db'],input_lufs=before,output_lufs=after,energy_delta_db=float(energy),matched_control_max_residual=residual,stereo_correlation_delta=float(rho_y-rho),protection_map_sha256=r['map_sha256'],protected=[[0,n]],editable=[],footprint=[[0,n]],localized_blocks_checked=(n+65535)//65536,common_scalar_invariant=True,quality='NOT_ASSESSED',execution_authority=False)
def execute_candidate(source_path,recipe,recipe_sha256,destination,*,cancel=lambda:False):
    """Current grants must be issued and marked IN_FLIGHT by external controller.
    No injected authorization callback. Live read at every side-effect boundary.
    """
    start=time.monotonic();dest=pathlib.Path(destination);owned=False
    try:
        require(sha(canon(recipe))==recipe_sha256,'RECIPE_PIN')
        source=pathlib.Path(source_path);require(source.is_file() and not source.is_symlink() and 0<source.stat().st_size<=64*1024**2,'SOURCE_FILE')
        raw=source.read_bytes();s=validate(recipe,raw)
        require(dest.is_absolute() and dest.parent.is_dir() and not dest.parent.is_symlink() and dest.parent.stat().st_uid==os.getuid() and dest.parent.stat().st_mode & 0o777==0o700 and not dest.exists() and not dest.is_symlink(),'OUTPUT_EXISTS_OR_PARENT')
        deadline=start+recipe['budget']['max_seconds']
        def live(phase):
            require(not cancel(),'CANCELLED')
            require(time.monotonic()<deadline,'TIME_BUDGET')
            require(authorize_live(recipe_sha256,json.loads(canon(recipe)),phase,dest) is True,'EXTERNAL_GRANT')
            require(time.monotonic()<deadline,'TIME_BUDGET')
        live('BEFORE_STAGE')
        # Durable exclusive local one-shot guard, even on refusal/rollback.
        lock=dest.parent/('.r48-attempt-'+recipe['authority']['run_id'])
        with lock.open('xb') as fd:
            fd.write(canon({'recipe_sha256':recipe_sha256,'destination':str(dest)})+b'\n')
            fd.flush();os.fsync(fd.fileno())
        os.chmod(lock,0o600)
        with tempfile.TemporaryDirectory(prefix='.akg-stage-',dir=dest.parent) as td:
            stage=pathlib.Path(td);(stage/'source.audio').write_bytes(raw);(stage/'recipe.json').write_bytes(canon(recipe))
            with (stage/'worker.log').open('wb') as log:
                child=subprocess.Popen([sys.executable,'-m','song_assets.r48_stereo_candidate','worker',td],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    while child.poll() is None:
                        require(not cancel(),'CANCELLED');require(time.monotonic()<deadline,'TIME_BUDGET')
                        time.sleep(.025)
                finally:
                    if child.poll() is None:
                        os.killpg(child.pid,signal.SIGKILL);child.wait()
            require(child.returncode==0,'WORKER_REFUSED:'+ (stage/'worker.log').read_text()[-1000:].strip())
            q=json.loads((stage/'worker.log').read_text());require(q['state']=='STAGED','WORKER_RESULT')
            wav=stage/'candidate.wav';require(sha(wav.read_bytes())==q['wav_sha256'] and q['source_sha256']==s['source_sha256'] and q['pcm_sha256']==s['pcm_sha256'] and q['clock_id']==recipe['technical_clock'] and q['protection_map_sha256']==recipe['map_sha256'] and q['common_scalar_invariant'] is True and q['arm']==recipe['arm'],'STAGE_BINDING')
            require(sha(source.read_bytes())==s['source_sha256'],'SOURCE_DRIFT')
            live('BEFORE_COMMIT')
            dest.mkdir(mode=0o700,exist_ok=False);owned=True
            os.replace(wav,dest/'candidate.wav')
            os.chmod(dest/'candidate.wav',0o600)
            with (dest/'candidate.wav').open('rb') as fd:os.fsync(fd.fileno())
            rate,z=wavfile.read(dest/'candidate.wav')
            require(rate==s['rate'] and z.shape==(s['frames'],2) and z.dtype==np.dtype('<f4') and sha(z.tobytes())==q['output_pcm_sha256'] and sha((dest/'candidate.wav').read_bytes())==q['wav_sha256'],'COMMIT_READBACK')
            q.update(run_id=recipe['authority']['run_id'],state='COMMITTED_PRIVATE_CANDIDATE',recipe_sha256=recipe_sha256,scope=recipe['scope'],elapsed_seconds=time.monotonic()-start,formal_adoption=False)
            with (dest/'.receipt.pending').open('xb') as out:
                out.write(canon(q)+b'\n');out.flush();os.fsync(out.fileno())
            live('PUBLISH_MARKER')
            require(sha(source.read_bytes())==s['source_sha256'],'SOURCE_DRIFT')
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
