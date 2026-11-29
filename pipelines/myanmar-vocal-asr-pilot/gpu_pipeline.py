#!/usr/bin/env python3
"""Bounded private separation + singing ASR pilot; no automatic claim admission."""
import argparse, hashlib, importlib.metadata, json, math, os, pathlib, shutil, sqlite3, subprocess, sys, tempfile, time
from datetime import datetime
from zoneinfo import ZoneInfo
P=pathlib.Path
PROFILE='mm-vocal-asr-pilot-v1'
MAX_BYTES=64*1024**2
MAX_SECONDS=600
WHISPER_SHA='e5b1a55b89c1367dacf97e3e19bfd829a01529dbfdeefa8caeb59b3f1b81dadb'
DEM_NAME='955717e8-8726e21a.th'

def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _sha(f)
def _sha(f):
    h=hashlib.sha256()
    for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def run(args, timeout=180, env=None):
    # Never emit tool stdout/stderr (may contain private lyrics or file names).
    return subprocess.run(args,check=True,timeout=timeout,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env).stdout

def probe(p):
    x=json.loads(run(['ffprobe','-v','error','-select_streams','a:0','-show_entries','format=duration:stream=sample_rate,channels','-of','json',str(p)],30))
    d=float(x['format']['duration'])
    if not math.isfinite(d) or not .5<=d<=MAX_SECONDS+1 or len(x['streams'])!=1:raise ValueError('invalid audio')
    return d

def idle():
    try:
        a=run(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits'],10).decode().strip()
        m=run(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],10).decode().strip().splitlines()
        return not a and len(m)==1 and len(m[0].split(','))==2 and all(int(v)<=l for v,l in zip(m[0].split(','),(512,5)))
    except Exception:return False

def window(day):
    n=datetime.now(ZoneInfo('Asia/Yangon'));return n.date().isoformat()==day and n.hour<6

def guard(root,day):
    if not window(day):raise RuntimeError('WINDOW_CLOSED')
    if shutil.disk_usage(root).free < 12*1024**3:raise RuntimeError('DISK_GUARD')
    if not idle():raise RuntimeError('GPU_BUSY_OR_UNKNOWN')

def verify_models(root):
    d=root/'models'/DEM_NAME; w=root/'models'/'large-v3.pt'
    receipt=json.loads((root/'model-receipt.json').read_text())
    for p,expected in ((d,receipt['demucs_sha256']),(w,WHISPER_SHA)):
        if not p.is_file() or sha(p)!=expected:raise ValueError('model hash mismatch')
    if not receipt['demucs_sha256'].startswith('8726e21a') or receipt['whisper_sha256']!=WHISPER_SHA:raise ValueError('upstream identity mismatch')
    required={'torch','torchaudio','demucs','openai-whisper','numpy'}
    if set(receipt['packages'])!=required or any(importlib.metadata.version(k)!=v for k,v in receipt['packages'].items()):raise ValueError('runtime package drift')
    return receipt

def validate_transcript(x,duration):
    if x.get('language')!='my' or x.get('status')!='UNVERIFIED_SINGING_ASR_CANDIDATE' or not isinstance(x.get('segments'),list):raise ValueError('schema/language')
    prev=0
    for s in x['segments']:
        a,b=float(s['start']),float(s['end'])
        if not (math.isfinite(a) and math.isfinite(b) and 0<=a<=b<=duration+1 and a>=prev-.5):raise ValueError('invalid timestamps')
        if not isinstance(s['text'],str):raise ValueError('invalid text')
        for key in ('avg_logprob','no_speech_prob','compression_ratio'):
            if not math.isfinite(float(s[key])):raise ValueError('invalid diagnostic')
        if not 0<=float(s['no_speech_prob'])<=1:raise ValueError('invalid probability')
        prev=a
    return x

def connect(p):
    c=sqlite3.connect(p,timeout=20);c.execute('PRAGMA journal_mode=WAL');c.executescript('''CREATE TABLE IF NOT EXISTS result (content_sha TEXT,profile TEXT,model_id TEXT,payload TEXT NOT NULL,PRIMARY KEY(content_sha,profile,model_id)); CREATE TABLE IF NOT EXISTS source (source_id TEXT PRIMARY KEY,content_sha TEXT,profile TEXT,model_id TEXT,status TEXT NOT NULL); CREATE TABLE IF NOT EXISTS attempts (source_id TEXT PRIMARY KEY,status TEXT,error TEXT,updated REAL);''');return c

def get_result(db,h,model_id):return db.execute('SELECT payload FROM result WHERE content_sha=? AND profile=? AND model_id=?',(h,PROFILE,model_id)).fetchone()

def process_track(root,db,source_id,source,receipt,day):
    h=sha(source); model_id=hashlib.sha256(json.dumps(receipt,sort_keys=True).encode()).hexdigest()
    cached=get_result(db,h,model_id)
    if cached:
        with db:db.execute('INSERT OR REPLACE INTO source VALUES(?,?,?,?,?)',(source_id,h,PROFILE,model_id,'DONE'))
        return 'REUSED'
    duration=probe(source);guard(root,day)
    with tempfile.TemporaryDirectory(prefix='track-',dir=root/'work') as tmp:
        t=P(tmp);out=t/'out';out.mkdir();inp=t/'track.wav'
        run(['ffmpeg','-nostdin','-v','error','-i',str(source),'-map','0:a:0','-ac','2','-ar','44100','-c:a','pcm_s16le',str(inp)],180)
        guard(root,day)
        # Separate processes release CUDA memory before next stage; no CPU fallback.
        run([sys.executable,str(root/'worker.py'),'separate',str(root),str(inp),str(out)],900)
        vocal=out/'955717e8'/'track'/'vocals.wav'
        accomp=out/'955717e8'/'track'/'no_vocals.wav'
        if not vocal.is_file() or not accomp.is_file():raise ValueError('missing stems')
        vd,ad=probe(vocal),probe(accomp)
        if max(abs(vd-duration),abs(ad-duration))>.5:raise ValueError('stem duration mismatch')
        vocal_sha=sha(vocal); accomp_sha=sha(accomp)
        guard(root,day)
        dest=t/'asr.json'
        run([sys.executable,str(root/'worker.py'),'transcribe',str(root),str(vocal),str(dest)],900)
        trans=validate_transcript(json.loads(dest.read_text()),vd)
        payload={'profile':PROFILE,'status':'PRIVATE_OBSERVATION_ONLY','source_sha256':h,'duration_s':duration,'vocal_sha256':vocal_sha,'accompaniment_sha256':accomp_sha,'models':receipt,'transcript':trans,'limitations':['stems are estimated; bleed and artifacts possible','forced Burmese language; code-switch and singing errors possible','timestamps are segment candidates, not syllable or phoneme alignment','no lyric or cultural fact admission','no raw audio or lyrics public export']}
        data=json.dumps(payload,ensure_ascii=False,allow_nan=False,sort_keys=True)
        with db:
            db.execute('INSERT INTO result VALUES(?,?,?,?)',(h,PROFILE,model_id,data))
            db.execute('INSERT OR REPLACE INTO source VALUES(?,?,?,?,?)',(source_id,h,PROFILE,model_id,'DONE'))
            db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?,?)',(source_id,'DONE',None,time.time()))
    return 'DONE'

def batch(root,manifest,day,limit):
    receipt=verify_models(root);guard(root,day)
    m=json.loads(manifest.read_text());assert m['profile']=='mm-acoustic-pilot-v1' and m['remote']=='bba_gdrive:Music/MM/audio'
    (root/'work').mkdir(exist_ok=True);db=connect(root/'gpu-observations.private.sqlite')
    selected=0;done=0;errors=0;model_id=hashlib.sha256(json.dumps(receipt,sort_keys=True).encode()).hexdigest()
    # Deterministic broad album sampling, same ordering as acoustic pilot.
    groups={}
    for r in m['audio']:groups.setdefault(str(P(r['path']).parent),[]).append(r)
    items=[]
    for i in range(max(map(len,groups.values()),default=0)):
        items.extend(g[i] for _,g in sorted(groups.items(),key=lambda x:hashlib.sha256(x[0].encode()).hexdigest()) if i<len(g))
    for r in items:
        if selected>=limit:break
        p=r['path'];q=pathlib.PurePosixPath(p);size=r['size']
        if q.is_absolute() or '..' in q.parts or any(ord(c)<32 for c in p) or not 0<size<=MAX_BYTES:continue
        if db.execute('SELECT 1 FROM source WHERE source_id=? AND model_id=? AND status=\'DONE\'',(r['id'],model_id)).fetchone():continue
        guard(root,day);selected+=1
        try:
            with tempfile.TemporaryDirectory(prefix='input-',dir=root/'work') as td:
                dst=P(td)/('source'+q.suffix.lower());run(['rclone','copyto','--no-traverse','--retries','1','--low-level-retries','1',m['remote']+'/'+p,str(dst)],180)
                if dst.stat().st_size!=size:raise ValueError('source size mismatch')
                process_track(root,db,r['id'],dst,receipt,day);done+=1
        except Exception as e:
            with db:db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?,?)',(r['id'],'FAILED',type(e).__name__,time.time()))
            errors+=1;print(json.dumps({'status':'STOPPED','attempts':selected,'done':done,'errors':errors,'error_type':type(e).__name__}),flush=True);db.close();return 1
        print(json.dumps({'attempts':selected,'done':done,'errors':errors}),flush=True)
    db.close();return 0

def main():
    os.umask(0o077);a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--manifest',type=P,required=True);a.add_argument('--date',required=True);a.add_argument('--limit',type=int,default=5);x=a.parse_args()
    if not 1<=x.limit<=10:a.error('pilot limit 1..10')
    raise SystemExit(batch(x.root.resolve(),x.manifest,x.date,x.limit))
if __name__=='__main__':main()
