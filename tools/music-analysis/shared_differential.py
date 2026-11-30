"""Baseline producer versus shared-context candidate on synthetic fixtures.

Runs on the qualified CPU host (pinned FFmpeg, pinned producer directory,
pinned CPU interpreter). Every arm runs in its own transient unit with
identical hard limits (bounded_unit.sh), so wall time and peak memory are
comparable. Complete canonical stage outputs are compared by SHA256; there is
no tolerance and no field is excluded. Synthetic audio only: no real song,
no quality claim, no reference truth.

  generate --out DIR [--quick]                 deterministic fixtures + manifest.json
  baseline --pipeline-dir D --source P --out J  one baseline arm (instrumented command count)
  compare   --fixtures M --pipeline-dir D --candidate-dir D --work W --out R [--reps 3] [--quick]
"""
import argparse,hashlib,json,os,pathlib,resource,subprocess,sys,time
P=pathlib.Path
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def memory():
    out={'ru_maxrss_self_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'ru_maxrss_children_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
    try:
        rel=open('/proc/self/cgroup').read().strip().split('::',1)[1].lstrip('/');cg=P('/sys/fs/cgroup')/rel
        for k in ('memory.peak','memory.max','pids.peak'):
            if (cg/k).is_file():out['cgroup_'+k.replace('.','_')]=(cg/k).read_text().strip()
    except Exception:pass
    return out
def music_like(n,sr,rng):
    """Deterministic chord/bass/melody/click mixture; synthetic, not a song."""
    import numpy as np
    t=np.arange(n)/sr;y=np.zeros(n);chords=[(261.63,329.63,392.00),(293.66,349.23,440.00),(349.23,440.00,523.25),(392.00,493.88,587.33)]
    for i in range(0,len(t),2*sr):
        c=chords[(i//(2*sr))%len(chords)];x=t[i:i+2*sr]
        for f in c:y[i:i+2*sr]+=.10*np.sin(2*np.pi*f*x)+.04*np.sin(2*np.pi*2*f*x)
        y[i:i+2*sr]+=.20*np.sin(2*np.pi*c[0]/2*x)
    melody=[523.25,587.33,659.25,587.33,783.99,659.25,587.33,523.25]
    for i in range(0,len(t),sr//2):
        f=melody[(i//(sr//2))%len(melody)];x=t[i:i+sr//2];y[i:i+sr//2]+=.08*np.sin(2*np.pi*f*x)*(1+.5*np.sin(2*np.pi*5*x))
    clicks=np.zeros(n);clicks[::sr//2]=1.0
    kernel=np.exp(-np.arange(int(.02*sr))*sr/(.005*sr));env=np.convolve(clicks,kernel)[:n]
    y+=.3*env+.002*rng.standard_normal(n)
    return y
def write_wave(path,data,sr,subtype='PCM_16'):
    import soundfile as sf;sf.write(str(path),data,sr,subtype=subtype,format='WAV')
def encode(src,dst,codec,extra=()):
    ffmpeg=P(subprocess.run(['bash','-c','command -v ffmpeg'],stdout=subprocess.PIPE,check=True).stdout.decode().strip())
    subprocess.run([str(ffmpeg),'-v','error','-nostdin','-y','-i',str(src),*extra,'-c:a',codec,str(dst)],check=True,timeout=600)
def generate(out,quick=False):
    import numpy as np
    rng=np.random.default_rng(20261201);out=P(out);out.mkdir(parents=True,exist_ok=True);rows=[];src44=out/'_src_stereo44100_121s.wav'
    def fixture(name,seconds,sr,channels,kind,encoder=None,subtype='PCM_16',expect=None):
        n=int(round(seconds*sr))
        if kind=='music':y=music_like(n,sr,rng)
        elif kind=='silence':y=np.zeros(n)
        elif kind=='noise':y=.2*rng.standard_normal(n)
        elif kind=='tone':y=.3*np.sin(2*np.pi*440*np.arange(n)/sr)
        elif kind=='antiphase':y=music_like(n,sr,rng)
        elif kind=='clipped':y=np.clip(music_like(n,sr,rng)*6,-1,1)
        elif kind=='inf':y=.2*np.sin(2*np.pi*440*np.arange(n)/sr).astype(np.float32);y[len(y)//2]=np.inf;y[len(y)//2+1]=np.nan
        data=y if channels==1 else np.stack([y,y if kind!='antiphase' else -y],axis=1)
        raw=out/(name+'.wav');write_wave(raw,data,sr,subtype)
        final=raw if encoder is None else out/(name+'.'+{'libmp3lame':'mp3','flac':'flac','libvorbis':'ogg','aac':'m4a'}[encoder])
        if encoder:encode(raw,final,encoder);raw.unlink()
        rows.append({'name':name,'path':str(final),'sha256':sha(final),'bytes':final.stat().st_size,'seconds':seconds,'sample_rate':sr,'channels':channels,'kind':kind,'subtype':subtype,'expect':expect});return final
    every=[] if quick else [
        ('mp3_stereo_44100_20s_music',20,44100,2,'music','libmp3lame','PCM_16','EQUIVALENT'),
        ('wav_stereo_44100_12s_clipped',12,44100,2,'clipped',None,'PCM_16','EQUIVALENT'),
        ('wav_stereo_44100_6s_music_24bit',6,44100,2,'music',None,'PCM_24','EQUIVALENT'),
        ('wav_stereo_96000_4s_music',4,96000,2,'music',None,'PCM_16','EQUIVALENT'),
        ('wav_mono_8000_4s_music',4,8000,1,'music',None,'PCM_16','EQUIVALENT'),
        ('flac_stereo_48000_15s_music',15,48000,2,'music','flac','PCM_16','EQUIVALENT'),
        ('ogg_stereo_44100_10s_music',10,44100,2,'music','libvorbis','PCM_16','EQUIVALENT'),
        ('m4a_stereo_44100_10s_music',10,44100,2,'music','aac','PCM_16','EQUIVALENT'),
        ('wav_stereo_44100_119s_music',119,44100,2,'music',None,'PCM_16','EQUIVALENT'),
        ('flac_stereo_44100_120s_music',120,44100,2,'music','flac','PCM_16','BOUNDARY_EXACT_CONTAINER'),
        ('mp3_stereo_44100_120s_music',120,44100,2,'music','libmp3lame','PCM_16','BOUNDARY_LOSSY'),
        ('wav_stereo_44100_4s_float_inf',4,44100,2,'inf',None,'FLOAT','BOTH_REJECT'),
        ('wav_stereo_48000_600s_oversize',600,48000,2,'music',None,'PCM_16','BOTH_REJECT'),
    ]
    for spec in every:fixture(*spec)
    for spec in [
        ('wav_stereo_44100_12s_music',12,44100,2,'music',None,'PCM_16','EQUIVALENT'),
        ('wav_mono_22050_8s_music',8,22050,1,'music',None,'PCM_16','EQUIVALENT'),
        ('mp3_stereo_44100_12s_music',12,44100,2,'music','libmp3lame','PCM_16','EQUIVALENT'),
        ('wav_stereo_44100_2s_silence',2,44100,2,'silence',None,'PCM_16','EQUIVALENT'),
        ('wav_mono_22050_0.6s_tone',.6,22050,1,'tone',None,'PCM_16','EQUIVALENT'),
        ('wav_stereo_44100_12s_antiphase',12,44100,2,'antiphase',None,'PCM_16','EQUIVALENT'),
        ('wav_stereo_44100_120s_music',120,44100,2,'music',None,'PCM_16','BOUNDARY_EXACT_CONTAINER'),
        ('wav_stereo_44100_121s_music',121,44100,2,'music',None,'PCM_16','CANDIDATE_OUT_OF_SCOPE'),
        ('wav_mono_22050_0.3s_tone',.3,22050,1,'tone',None,'PCM_16','BOTH_REJECT'),
        ('wav_stereo_3s_noise',3,44100,2,'noise',None,'PCM_16','EQUIVALENT'),
    ]:fixture(*spec)
    (out/'empty.wav').write_bytes(b'')
    rows.append({'name':'empty.wav','path':str(out/'empty.wav'),'sha256':sha(out/'empty.wav'),'bytes':0,'seconds':0,'sample_rate':None,'channels':None,'kind':'empty','subtype':None,'expect':'BOTH_REJECT'})
    (out/'notaudio.wav').write_bytes(b'this is not audio\n'*100)
    rows.append({'name':'notaudio.wav','path':str(out/'notaudio.wav'),'sha256':sha(out/'notaudio.wav'),'bytes':1800,'seconds':None,'sample_rate':None,'channels':None,'kind':'notaudio','subtype':None,'expect':'BOTH_REJECT'})
    corrupt=out/'corrupt.wav';corrupt.write_bytes(bytes(rng.integers(0,256,200000,dtype=np.uint8)))
    rows.append({'name':'corrupt.wav','path':str(corrupt),'sha256':sha(corrupt),'bytes':200000,'seconds':None,'sample_rate':None,'channels':None,'kind':'corrupt','subtype':None,'expect':'BOTH_REJECT'})
    full=out/'truncated.wav';write_wave(full,music_like(44100*12,44100,rng),44100);raw=full.read_bytes();full.write_bytes(raw[:len(raw)//3])
    rows.append({'name':'truncated.wav','path':str(full),'sha256':sha(full),'bytes':full.stat().st_size,'seconds':12,'sample_rate':44100,'channels':2,'kind':'truncated','subtype':'PCM_16','expect':'RECORD_BEHAVIOR'})
    warm=out/'warm_9s_music.wav';write_wave(warm,music_like(9*22050,22050,np.random.default_rng(777)),22050)   # per-process JIT warm-up input, never measured
    manifest={'format':'shared-differential-fixtures/1','synthetic_only':True,'seed':20261201,'generator_sha256':sha(__file__),'warm_fixture':{'path':str(warm),'sha256':sha(warm)},'fixtures':rows}
    (out/'manifest.json').write_text(canonical(manifest));print(canonical({'status':'FIXTURES_GENERATED','count':len(rows),'manifest_sha256':sha(out/'manifest.json')}))
def baseline(pipeline_dir,source,out,warm=None):
    """One baseline arm: the unmodified pinned producer with command counting (harness-side only)."""
    sys.path.insert(0,str(pipeline_dir));import acoustic,features
    calls=[];orig=acoustic.command
    def counting(args,timeout=120):calls.append([str(a) for a in args]);return orig(args,timeout)
    acoustic.command=counting;features.command=counting
    result={'format':'shared-differential-arm/1','arm':'baseline','source_sha256':sha(source),'stages':{}}
    if warm:   # compile numba/JIT paths and fill caches in THIS process before anything is timed
        for fn in (features.basic,features.harmonic_structure,features.production):fn(str(warm))
        calls.clear()
    def classify():
        mono=sum(1 for c in calls if '-ac' in c and c[c.index('-ac')+1]=='1');stereo=sum(1 for c in calls if '-ac' in c and c[c.index('-ac')+1]=='2')
        return {'ffmpeg_calls':len(calls),'mono_decode':mono,'stereo_decode':stereo,'ffmpeg_calls_argv':calls}
    try:
        import knowledge_consumption.runtime as kr
        for name,fn in (('acoustic',features.basic),('harmony_structure',features.harmonic_structure),('production',features.production)):
            t=time.perf_counter_ns();payload=fn(str(source));ns=time.perf_counter_ns()-t
            try:kr.validate_observation(name,payload,None,None,None);valid=True
            except Exception as e:valid=type(e).__name__+': '+str(e)[:80]
            result['stages'][name]={'payload_sha256':digest(payload),'compute_ns':ns,'production_validator':valid}
        result['status']='DONE'
    except Exception as e:result['status']='FAILED';result['error']={'type':type(e).__name__,'message':str(e)[:300]}
    result['counts']=classify();result['memory']=memory()
    tmp=P(out).with_suffix('.part');tmp.write_text(canonical(result));os.replace(tmp,P(out));print(canonical({'status':result['status'],'out':str(out)}))
    return 0 if result['status']=='DONE' else 2
def candidate(pipeline_dir,candidate_dir,source,root,db,profile,pins,out,warm=None):
    """One candidate arm in-process: warm-up track (fresh root, not measured), then the measured track."""
    sys.path.insert(0,str(pipeline_dir));import shutil,tempfile
    from shared_pipeline import candidate as c
    if warm:
        with tempfile.TemporaryDirectory(dir=root.parent) as td:
            w=c.run_track(P(td)/'r',P(td)/'w.sqlite','warm',P(warm),None,lp_profile(profile),None,pipeline_dir=P(pipeline_dir),pins=json.loads(P(pins).read_text()))
            if w['status']!='DONE':raise RuntimeError('warm-up failed: '+canonical(w.get('error')))
    shutil.rmtree(root,ignore_errors=True);r=c.run_track(root,P(db),P(source).name,P(source),None,lp_profile(profile),None,pipeline_dir=P(pipeline_dir),pins=json.loads(P(pins).read_text()))
    r['arm']='candidate';r['source_sha256']=sha(source)
    tmp=P(out).with_suffix('.part');tmp.write_text(canonical(r));os.replace(tmp,P(out));return 0 if r['status']=='DONE' else 2
def lp_profile(p):
    import language_profile;return language_profile.load(p)
def compare(x):
    fixtures=json.loads(P(x.fixtures).read_text());work=P(x.work);work.mkdir(parents=True,exist_ok=True);(work/'tmp').mkdir(exist_ok=True);(work/'numba-cache').mkdir(exist_ok=True)
    profile=work/'profile.json';profile.write_text(canonical({'id':'shared-candidate-synthetic','remote':'synthetic:local','language':'my','culture':'Synthetic differential fixtures, not music truth','timezone':'Asia/Yangon','start_hour':0,'end_hour':24,'namespace':'music.my','knowledge':False,'asr_backends':[]}))
    pins=work/'pins.json';pins.write_text(canonical(x.pins))
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',NUMBA_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='',NUMBA_CACHE_DIR=str(work/'numba-cache'),TMPDIR=str(work/'tmp'))
    bounded=str(P(__file__).with_name('bounded_unit.sh'));here=str(P(__file__).resolve().parent);arms={'baseline':None,'candidate':None}
    def unit(name,cmd):
        r=subprocess.run(['bash',bounded,name,x.memory_max,str(x.tasks_max),str(x.runtime_max),'--',*cmd],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,text=True,timeout=x.runtime_max+120)
        line=[l for l in r.stdout.splitlines() if l.startswith('{')]
        return (json.loads(line[-1]) if line else {'unit_receipt':'missing','stderr':r.stderr[-400:]}),r.returncode
    def run_arm(arm,fx,tag):
        out=work/f'{tag}-{arm}.json'
        warm=fixtures.get('warm_fixture',{}).get('path')
        if arm=='baseline':cmd=[x.python,'-B',__file__,'baseline','--pipeline-dir',x.pipeline_dir,'--source',fx['path'],'--out',str(out),'--warm',warm]
        else:
            import shutil;root=work/f'{tag}-root';shutil.rmtree(root,ignore_errors=True)   # always a fresh ledger: measured runs must be DONE paths
            cmd=[x.python,'-B',__file__,'candidate','--pipeline-dir',x.pipeline_dir,'--candidate-dir',x.candidate_dir,'--source',fx['path'],'--root',str(root),'--db',str(root/'shared.private.sqlite'),'--profile',str(profile),'--pins',str(pins),'--out',str(out),'--warm',warm]
        receipt,rc=unit(f'akg-arm-{tag}-{arm}',cmd);data=json.loads(out.read_text()) if out.is_file() else {}
        return {'unit':receipt,'rc':rc,'data':data}
    report={'format':'shared-differential-report/1','synthetic_only':True,'no_tolerance':True,'reps':x.reps,'limits':{'memory_max':x.memory_max,'tasks_max':x.tasks_max,'runtime_max_sec':x.runtime_max,'threads':1},
            'pipeline_dir':str(x.pipeline_dir),'pipeline_sha256sums':sha(P(x.pipeline_dir)/'SHA256SUMS'),'candidate_dir':str(x.candidate_dir),'candidate_code':digest({p.name:sha(p) for p in sorted(P(x.candidate_dir).glob('*.py'))}),
            'ffmpeg_sha256':sha(subprocess.run(['bash','-c','command -v ffmpeg'],stdout=subprocess.PIPE,text=True).stdout.strip()),'python':x.python,'fixtures':[]}
    verdicts={}
    for fx in fixtures['fixtures']:
        row={'fixture':fx['name'],'expect':fx['expect'],'sha256':fx['sha256'],'runs':[]};stages=('acoustic','harmony_structure','production')
        for rep in range(x.reps+1):
            order=('baseline','candidate') if rep%2==0 else ('candidate','baseline')
            for arm in order:
                try:row['runs'].append({'rep':rep,'arm':arm,**run_arm(arm,fx,f"{fx['name']}-r{rep}")})
                except Exception as e:row['runs'].append({'rep':rep,'arm':arm,'error':type(e).__name__+': '+str(e)[:200]})
        base=[r for r in row['runs'] if r['arm']=='baseline' and r.get('data',{}).get('status')=='DONE'];cand=[r for r in row['runs'] if r['arm']=='candidate' and r.get('data',{}).get('status')=='DONE']
        def digests(runs,arm):
            return [{s:(r['data']['stages'][s]['payload_sha256']) for s in stages} for r in runs]
        bd,cd=digests(base,'baseline'),digests(cand,'candidate')
        measured=[r for r in row['runs'] if r['rep']>0]
        if len(base)==x.reps+1 and len(cand)==x.reps+1:
            same=all(d==bd[0] for d in bd) and all(d==cd[0] for d in cd) and bd[0]==cd[0]
            verdict='EQUIVALENT' if same else 'MISMATCH'
        elif not cand:
            code=(next((r['data'].get('error',{}).get('code') for r in row['runs'] if r['arm']=='candidate' and r.get('data')),'NO_RECEIPT'))
            verdict='CANDIDATE_OUT_OF_SCOPE' if code in ('DURATION_OUT_OF_SCOPE','DURATION_BOUNDARY_AMBIGUOUS') and base else ('BOTH_REJECT' if not base else 'CANDIDATE_REJECTED:'+str(code))
        elif not base:verdict='CANDIDATE_ONLY'
        else:verdict='PARTIAL'
        row['verdict']=verdict
        def med(runs,key):
            v=sorted(r['data'][key] for r in runs if key in r.get('data',{}));return v[len(v)//2] if v else None
        def stage_med(runs):
            out={}
            for s in stages:
                v=sorted(r['data']['stages'][s]['compute_ns'] for r in runs if s in r.get('data',{}).get('stages',{}))
                if v:out[s]=v[len(v)//2]
            return out
        def wall_sum(m):return sum(m.values()) if m else None
        bm,cm=[r for r in measured if r['arm']=='baseline' and r.get('data',{}).get('status')=='DONE'],[r for r in measured if r['arm']=='candidate' and r.get('data',{}).get('status')=='DONE']
        def peaks(runs):
            v=[]
            for r in runs:
                peak=r['unit'].get('memory_peak_bytes');v.append(int(peak) if isinstance(peak,int) or (isinstance(peak,str) and peak.isdigit()) else None)
            v=[p for p in v if p is not None];v.sort();return v[len(v)//2] if v else None
        row['summary']={'baseline_stage_compute_ns_median':stage_med(bm),'candidate_stage_compute_ns_median':stage_med(cm),
            'baseline_compute_ns_sum_median':wall_sum(stage_med(bm)),'candidate_compute_ns_sum_median':wall_sum(stage_med(cm)),
            'baseline_wall_ns_median':med(bm,'wall_ns') if bm and 'wall_ns' in bm[0]['data'] else None,'candidate_wall_ns_median':med(cm,'wall_ns'),
            'baseline_peak_bytes_median':peaks(bm),'candidate_peak_bytes_median':peaks(cm),
            'baseline_counts':bm[0]['data']['counts'] if bm and 'counts' in bm[0]['data'] else None,'candidate_counts':cm[0]['data']['counts'] if cm else None,
            'candidate_retained_array_bytes':cm[0]['data'].get('retained_array_bytes') if cm else None,'candidate_memory':cm[0]['data'].get('memory') if cm else None,
            'baseline_unit_wall_ms_median':sorted(r['unit'].get('wall_ms',0) for r in bm)[len(bm)//2] if bm else None,'candidate_unit_wall_ms_median':sorted(r['unit'].get('wall_ms',0) for r in cm)[len(cm)//2] if cm else None,
            'candidate_errors':sorted({canonical(r['data'].get('error')) for r in row['runs'] if r['arm']=='candidate' and 'data' in r and r['data'].get('status')!='DONE'}|{canonical({'run_error':r['error']}) for r in row['runs'] if r['arm']=='candidate' and 'error' in r}),'baseline_errors':sorted({canonical(r['data'].get('error')) for r in row['runs'] if r['arm']=='baseline' and 'data' in r and r['data'].get('status')!='DONE'}|{canonical({'run_error':r['error']}) for r in row['runs'] if r['arm']=='baseline' and 'error' in r})}
        report['fixtures'].append(row);verdicts[verdict]=verdicts.get(verdict,0)+1
        print(canonical({'fixture':fx['name'],'expect':fx['expect'],'verdict':verdict}),flush=True)
        tmp=P(x.out).with_suffix('.part');tmp.write_text(canonical(report));os.replace(tmp,P(x.out))
    report['verdict_counts']=verdicts
    unexpected=[r['fixture'] for r in report['fixtures'] if r['expect']=='EQUIVALENT' and r['verdict']!='EQUIVALENT']
    report['status']='PASS' if not unexpected and not verdicts.get('MISMATCH') else 'FAIL';report['unexpected']=unexpected
    tmp=P(x.out).with_suffix('.part');tmp.write_text(canonical(report));os.replace(tmp,P(x.out))
    print(canonical({'status':report['status'],'verdict_counts':verdicts,'unexpected':unexpected,'report':str(x.out),'report_sha256':sha(x.out)}));return 0 if report['status']=='PASS' else 1
def main():
    os.umask(0o077);a=argparse.ArgumentParser();s=a.add_subparsers(dest='mode',required=True)
    g=s.add_parser('generate');g.add_argument('--out',type=P,required=True);g.add_argument('--quick',action='store_true')
    b=s.add_parser('baseline');b.add_argument('--pipeline-dir',type=P,required=True);b.add_argument('--source',type=P,required=True);b.add_argument('--out',type=P,required=True);b.add_argument('--warm',type=P)
    k=s.add_parser('candidate');k.add_argument('--pipeline-dir',type=P,required=True);k.add_argument('--candidate-dir',type=P,required=True);k.add_argument('--source',type=P,required=True);k.add_argument('--root',type=P,required=True);k.add_argument('--db',type=P,required=True);k.add_argument('--profile',type=P,required=True);k.add_argument('--pins',type=P,required=True);k.add_argument('--out',type=P,required=True);k.add_argument('--warm',type=P)
    c=s.add_parser('compare');c.add_argument('--fixtures',type=P,required=True);c.add_argument('--pipeline-dir',type=P,required=True);c.add_argument('--candidate-dir',type=P,required=True);c.add_argument('--work',type=P,required=True);c.add_argument('--out',type=P,required=True)
    c.add_argument('--python',required=True);c.add_argument('--reps',type=int,default=3);c.add_argument('--pins',default='{}');c.add_argument('--memory-max',default=str(2*1024**3));c.add_argument('--tasks-max',default='64');c.add_argument('--runtime-max',type=int,default=600)
    x=a.parse_args()
    if x.mode=='generate':generate(x.out,x.quick)
    elif x.mode=='baseline':raise SystemExit(baseline(x.pipeline_dir,x.source,x.out,x.warm))
    elif x.mode=='candidate':raise SystemExit(candidate(x.pipeline_dir,x.candidate_dir,x.source,x.root,x.db,x.profile,x.pins,x.out,x.warm))
    else:
        x.pins=json.loads(x.pins);raise SystemExit(compare(x))
if __name__=='__main__':main()
