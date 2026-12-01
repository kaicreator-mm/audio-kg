"""Targeted successor lifecycle regression; private synthetic copies only."""
import json,pathlib,sqlite3,sys,shutil
from shared_pipeline import candidate as c
from shared_pipeline.contracts import sha_file
from language_profile import load
P=pathlib.Path
d,s,e=map(P,sys.argv[1:])
pins={'producer_sha256sums':'9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa','ffmpeg_sha256':'bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6','ffprobe_sha256':'a6dac1e9e8631e04075d06854cc4069308aec279bb04683b4a0bca5e4f54b2fe'}
profile=load(e/'full-run/profile.json')
paired=json.loads((d/'paired-report.json').read_text());assert paired['status']=='PASS'
name='wav_stereo_44100_12s_music';fx=e/'full'/(name+'.wav')
row=next(x for x in json.loads((e/'full/manifest.json').read_text())['fixtures'] if x['name']==name)
assert sha_file(fx)==row['sha256']
out=d/'residual-report.json';assert not out.exists()
report={'status':'INCOMPLETE','cases':[],'paired_report_sha256':sha_file(d/'paired-report.json'),'acceptedClaims':0}
def counts(db):
    if not db.exists():return {'stage':0,'completion':0,'completion_binding':0}
    with sqlite3.connect(db) as conn:return {k:conn.execute('SELECT COUNT(*) FROM '+k).fetchone()[0] for k in ('stage','completion','completion_binding')}
def run(root,db,src=fx,source_id=name,hooks=None,pin=pins,expected=row['sha256']):
    return c.run_track(root,db,source_id,src,expected,profile,None,pipeline_dir=s,pins=pin,hooks=hooks)
def record(tag,ok,r,db):
    report['cases'].append({'scenario':tag,'pass':bool(ok),'receipt':r,'db':counts(db)})
    out.write_text(json.dumps(report,sort_keys=True));print(tag,bool(ok),r['status'],r.get('error'),flush=True)
    assert ok,tag
def fresh(tag):
    root=d/('residual-'+tag);root.mkdir();return root,root/'obs.sqlite'
# Use existing successful candidate DB; verify exact measurement and zero feature recompute.
root=d/('paired-'+name);db=root/'obs.sqlite';before=counts(db)
old=next(x['receipt'] for x in paired['cases'] if x['fixture']==name)
r=run(root,db)
record('reuse',r['status']=='DONE' and r['completion']=='UNCHANGED' and r['measurement']==old['measurement'] and all(x['status']=='REUSED' for x in r['stages'].values()) and not any(r['counts'].values()) and before==counts(db),r,db)
class Hooks:
    def after_stage(self,name,status):pass
    def before_verify(self):pass
    def before_complete(self):pass
root,db=fresh('stage_failure')
class Fail(Hooks):
    def after_stage(self,name,status):
        if name=='acoustic':raise RuntimeError('synthetic stage failure')
r=run(root,db,hooks=Fail())
record('stage_failure',r['status']=='FAILED' and counts(db)=={'stage':1,'completion':0,'completion_binding':0},r,db)
r=run(root,db)
record('stage_recovery',r['status']=='DONE' and r['stages']['acoustic']['status']=='REUSED' and counts(db)=={'stage':3,'completion':1,'completion_binding':1} and c.verify_replay(db,name,profile,None,pipeline_dir=s,pins=pins)['measurement']==r['measurement'],r,db)
root,db=fresh('source_drift');src=root/'source.wav';shutil.copyfile(fx,src)
class Drift(Hooks):
    def after_stage(self,name,status):
        if name=='acoustic':
            with src.open('ab') as f:f.write(b'\0')
r=run(root,db,src=src,hooks=Drift())
record('source_drift',r['status']=='FAILED' and r['error'].get('code')=='ORIGINAL_STAT_DRIFT' and counts(db)['completion']==counts(db)['completion_binding']==0,r,db)
root,db=fresh('pin_mismatch')
r=run(root,db,pin=pins|{'ffmpeg_sha256':'0'*64})
record('pin_mismatch',r['status']=='FAILED' and r['error'].get('code')=='RUNTIME_PIN_MISMATCH' and not db.exists(),r,db)
assert sha_file(fx)==row['sha256']
report['status']='PASS';out.write_text(json.dumps(report,sort_keys=True));print('REPORT',sha_file(out),flush=True)
