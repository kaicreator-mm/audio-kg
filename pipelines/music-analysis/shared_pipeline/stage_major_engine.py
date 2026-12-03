"""Opt-in stage-major engine for the unchanged default producer (v0.2.0 A2).

The default per-track pipeline (unified.py) is not modified. When selected, the
original batch/track control flow, ledger, integrity checks, guards and
knowledge review run unchanged; only the computation seam is served from the
verified artifacts of one completed stage-major run for the same source bytes:

    features.basic/harmonic_structure/production/arrangement/pitch/link_text_pitch
    unified.worker (separate, whisper, omni)

Before a GPU-derived artifact is used, the engine rebuilds track.wav and
vocal16.wav with the original transcode and requires their bytes to equal the
stage-major artifacts. A track without a completed stage-major result fails
closed. The research orchestration ledger is never read by the knowledge path
and nothing here admits knowledge. Provenance goes to an additive side table
and changes no stage or plan identity, so stage rows and completions are
interchangeable with the original engine in both directions.
"""
import argparse,contextlib,hashlib,json,pathlib,sqlite3,sys,time,types
P=pathlib.Path
HERE=P(__file__).resolve().parent;PIPELINE=HERE.parent
if str(PIPELINE) not in sys.path:sys.path.insert(0,str(PIPELINE))
import unified,acoustic
ENGINE='stage-major-resident/1'
PHASES=('cpu','prepare','demucs','stem_cpu','omni','whisper','finalize')
STEMS=('bass','drums','other','vocals')
OBS=('acoustic','harmony_structure','production','separation','arrangement','vocal_pitch','asr_omni','association_omni','asr_whisper','association_whisper')
ART=('separation_input','bass','drums','other','vocals','vocal16','asr_omni_raw','asr_whisper_raw')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def digest(path):return hashlib.sha256(P(path).read_bytes()).hexdigest()

class Run:
    """One completed measured stage-major arm, read back from real bytes."""
    def __init__(self,report_path,report_sha256,config_path,config_sha256):
        require(unified.valid_hash(report_sha256) and unified.valid_hash(config_sha256),'run and config pins')
        raw=P(report_path).read_bytes();require(hashlib.sha256(raw).hexdigest()==report_sha256,'stage-major report pin')
        report=unified.strict_json(raw);require(isinstance(report,dict) and report.get('format')=='stage-major-arm-report/1' and report.get('status')=='DONE' and report.get('arm')=='stage-major' and report.get('measured') is True and report.get('acceptedClaims')==0,'a completed measured stage-major arm is required')
        require(report.get('config_sha256')==config_sha256,'run was not made with this config')
        craw=P(config_path).read_bytes();require(hashlib.sha256(craw).hexdigest()==config_sha256,'stage-major config pin');cfg=unified.strict_json(craw)
        require(cfg.get('format')=='stage-major-runtime/1' and cfg.get('git')==report.get('git'),'stage-major config')
        self.root=P(report['root']).resolve();require(self.root.is_dir(),'stage-major root')
        self.plan=report['plan'];require(unified.valid_hash(self.plan),'run plan identity');self.config_sha256=config_sha256;self.report_sha256=report_sha256;self.git=cfg['git']
        self.models={name:{k:v['sha256'] for k,v in env['models'].items()} for name,env in cfg['gpu'].items()}
        db=sqlite3.connect((self.root/'orchestration.sqlite').as_uri()+'?mode=ro',uri=True)
        try:
            require(db.execute('PRAGMA integrity_check').fetchone()[0]=='ok','orchestration ledger integrity')
            rows=db.execute('SELECT ordinal,name,receipt FROM phase ORDER BY ordinal').fetchall()
            require([r[:2] for r in rows]==list(enumerate(PHASES)),'phase coverage')
            roles={}
            for ordinal,_,receipt in rows:
                r=json.loads(receipt);require(r['plan']==self.plan and r['phase'] in PHASES,'phase receipt binding')
                for sid,out in r['outputs'].items():
                    if ordinal==0:roles.setdefault(sid,{})['source']=r['inputs'][sid]['source']   # the snapshot every later role depends on
                    for role,a in out.items():require(role not in roles.get(sid,{}),'duplicate role');roles.setdefault(sid,{})[role]=a
            done={t:(t,p,s,m) for t,p,s,m in db.execute('SELECT track,plan,source_sha,measurement FROM completion')}
        finally:db.close()
        self.tracks={};self.source={};self.by_artifact={}
        for t in report['tracks']:
            sid=t['id'];r=roles.get(sid);require(isinstance(r,dict) and set(ART)<=set(r) and 'validated_observations' in r,'run artifacts')
            require(done.get(sid)==(sid,self.plan,t['source_sha256'],unified.hash_json(r)),'completion binding')
            arts={}
            for role in ART+('validated_observations',):
                p=(self.root/r[role]['path']).resolve();require(p.is_relative_to(self.root) and p.is_file() and not p.is_symlink() and digest(p)==r[role]['sha256'],'run artifact drift: '+sid+':'+role);arts[role]=(p,r[role]['sha256'])
            obs=unified.strict_json(arts['validated_observations'][0].read_bytes())['observations']
            require(set(obs)==set(OBS) and all(unified.hash_json(obs[k])==t['observations'][k] for k in OBS) and all(arts[k][1]==t['artifacts'][k] for k in ART),'observation readback binding')
            require(t['source_sha256'] not in self.tracks,'distinct sources');self.tracks[t['source_sha256']]={'id':sid,'observations':obs,'artifacts':arts};self.source[t['source_sha256']]=t['source_sha256']
            # Different sources may legitimately share artifact bytes (same PCM in
            # another container, silence); such roles are listed for each of them.
            for role in ('separation_input','vocals','vocal16'):self.by_artifact.setdefault((role,arts[role][1]),[]).append(t['source_sha256'])
    def content(self,path,kind,prefer=None):
        """Content whose source or named artifact has exactly these bytes.
        Identical bytes shared by several tracks give the same outputs for every
        artifact-derived role, so the track already in progress is preferred."""
        h=digest(path)
        hits=[self.source[h]] if kind=='source' and h in self.source else self.by_artifact.get((kind,h),[]) if kind!='source' else []
        require(hits,'no completed stage-major result for this content ('+kind+')')
        return prefer if prefer in hits else hits[0]
    def check_model(self,modelroot,action):
        """The serving artifacts must come from the weights this root's receipts declare."""
        root=P(modelroot);names=('omni',) if action=='omni' else ('demucs_whisper',)
        for name in names:
            if name=='omni':
                receipt=unified.strict_json((root/'omni-receipt.json').read_bytes());items=[('cache/'+i['path'],i['sha256']) for i in receipt['files']]
            else:
                receipt=unified.strict_json((root/'model-receipt.json').read_bytes());items=[('models/955717e8-8726e21a.th',receipt['demucs_sha256']),('models/large-v3.pt',receipt['whisper_sha256'])]
            require(all(self.models[name].get(k)==v for k,v in items),'model identity differs from the stage-major run: '+name)

class Serving:
    """The substituted seam for one batch; records what it served."""
    def __init__(self,run):self.run=run;self.served={};self.original_track=unified.track;self.asr_context=None;self.asr_used=set();self.current=None
    def payload(self,content,role):
        require(role in OBS,'observation role');value=self.run.tracks[content]['observations'][role]
        self.served.setdefault(content,set()).add(role)
        return unified.strict_json(unified.canonical(value).encode())   # private copy; the run's objects are never handed out
    def source_role(self,path,role):
        self.current=self.run.content(path,'source');return self.payload(self.current,role)
    def artifact_role(self,path,kind,role=None):
        self.current=self.run.content(path,kind,self.current);return self.payload(self.current,role) if role else self.current
    def association(self,transcript):
        # The original derives the transcript from the served raw ASR output;
        # it must equal the run's validated ASR observation for that backend.
        require(self.asr_context is not None,'association before any ASR result');obs=self.run.tracks[self.asr_context]['observations']
        for backend in ('omni','whisper'):
            if backend not in self.asr_used and unified.canonical(obs['asr_'+backend])==unified.canonical(transcript):
                self.asr_used.add(backend);return self.payload(self.asr_context,'association_'+backend)
        raise ValueError('association transcript does not match a served ASR observation')
    def features(self):
        run=self
        class Features(types.ModuleType):
            def basic(self,path):return run.source_role(path,'acoustic')
            def harmonic_structure(self,path):return run.source_role(path,'harmony_structure')
            def production(self,path):return run.source_role(path,'production')
            def arrangement(self,stems):return run.artifact_role(stems['vocals'],'vocals','arrangement')
            def pitch(self,path):return run.artifact_role(path,'vocals','vocal_pitch')
            def link_text_pitch(self,transcript,pitch,language='my'):return run.association(transcript)
        return Features('features')
    def worker(self,python,action,modelroot,src,dst,root,day,profile):
        # Original disk/window guards. No GPU is used by this engine.
        unified.guard(root,day,False,profile);self.run.check_model(modelroot,action)
        if action=='separate':
            # track.wav was just rebuilt by the original transcode from the verified source.
            content=self.artifact_role(src,'separation_input');t=self.run.tracks[content]
            require(unified.hash_json(t['observations']['separation']['stems'])==unified.hash_json({k:t['artifacts'][k][1] for k in STEMS}),'separation observation stems')
            out=dst/'955717e8'/'track';require(not out.exists(),'fresh stem output');out.mkdir(parents=True)
            for stem in STEMS:self.copy(t,stem,out/(stem+'.wav'))
        elif action in ('whisper','omni'):
            content=self.artifact_role(src,'vocal16');src_path,h=self.run.tracks[content]['artifacts']['asr_'+action+'_raw']
            require(digest(src_path)==h,'ASR raw artifact drift');raw=src_path.read_bytes();unified.strict_json(raw);require(not dst.exists(),'fresh ASR output');dst.write_bytes(raw)
            self.asr_context=content;self.asr_used=set()
        else:raise ValueError('unsupported worker action')
        self.served.setdefault(content,set()).add('worker:'+action)
    def copy(self,track,role,dest):
        src,h=track['artifacts'][role];require(digest(src)==h,'artifact drift: '+role);dest.write_bytes(src.read_bytes());require(digest(dest)==h,'artifact copy drift: '+role)
    def track(self,db,source_id,src,work,x,cfg,*,lifecycle=None):
        # Forward the opt-in SAP lifecycle through the existing serving seam.
        # No second producer or new GPU dispatch. A failed lifecycle remains
        # partial and cannot be represented as a completed serving receipt.
        self.current=None
        h=self.original_track(db,source_id,src,work,x,cfg,lifecycle=lifecycle) if lifecycle is not None else self.original_track(db,source_id,src,work,x,cfg)
        stages=dict(lifecycle.ids) if lifecycle is not None else {n:i for n,i in db.execute('SELECT name,identity FROM stage WHERE content_sha=?',(h,))}
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS engine_provenance(content_sha TEXT NOT NULL,source_id TEXT NOT NULL,engine TEXT NOT NULL,run_plan TEXT NOT NULL,run_config_sha256 TEXT NOT NULL,git_head TEXT NOT NULL,git_tree TEXT NOT NULL,run_root TEXT NOT NULL,stages TEXT NOT NULL,served TEXT NOT NULL,recorded_utc TEXT NOT NULL,PRIMARY KEY(content_sha,source_id,engine))')
            db.execute('INSERT OR REPLACE INTO engine_provenance VALUES(?,?,?,?,?,?,?,?,?,?,?)',(h,source_id,ENGINE,self.run.plan,self.run.config_sha256,self.run.git['head'],self.run.git['tree'],str(self.run.root),unified.canonical(stages),unified.canonical(sorted(self.served.get(h,()))),time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())))
        return h

@contextlib.contextmanager
def serving(run):
    """Substitute the seam; everything else in unified runs unchanged."""
    real_features=sys.modules.get('features');real_worker,real_track=unified.worker,unified.track;s=Serving(run)
    sys.modules['features']=s.features();unified.worker=s.worker;unified.track=s.track
    try:yield s
    finally:
        if real_features is None:sys.modules.pop('features',None)
        else:sys.modules['features']=real_features
        unified.worker,unified.track=real_worker,real_track

def main():
    a=argparse.ArgumentParser(add_help=False);a.add_argument('--stage-major-run',type=P,required=True);a.add_argument('--stage-major-report-sha256',required=True);a.add_argument('--stage-major-config',type=P,required=True);a.add_argument('--stage-major-config-sha256',required=True)
    e,rest=a.parse_known_args();run=Run(e.stage_major_run,e.stage_major_report_sha256,e.stage_major_config,e.stage_major_config_sha256)
    with serving(run):sys.argv=[sys.argv[0],*rest];unified.main()
if __name__=='__main__':main()
