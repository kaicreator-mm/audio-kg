#!/usr/bin/env python3
"""Private, bounded music-observation pipeline. No knowledge admission or model download."""
import argparse, hashlib, importlib.metadata, json, math, os, pathlib, shutil, sqlite3, subprocess, tempfile, time
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

PROFILE = 'mm-acoustic-pilot-v1'
SR = 22050
MAX_SECONDS = 600
MAX_BYTES = 64 * 1024 * 1024
AUDIO_EXT = {'.mp3', '.wav', '.flac', '.m4a', '.ogg', '.opus', '.aac', '.aiff'}


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def stable_hash(s):
    return hashlib.sha256(s.encode()).hexdigest()


def command(args, timeout=120):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout).stdout


def probe(path):
    data = json.loads(command(['ffprobe','-v','error','-select_streams','a:0','-show_entries', 'stream=sample_rate,channels,codec_name:format=duration','-of','json',str(path)], 30))
    stream = data['streams'][0]
    duration = float(data['format']['duration'])
    if not math.isfinite(duration) or not 0.5 <= duration <= MAX_SECONDS:
        raise ValueError('duration outside profile')
    return {'duration_s':duration,'sample_rate':int(stream['sample_rate']),'channels':int(stream['channels']),'codec':stream['codec_name']}


def decode(path):
    import numpy as np
    raw = command(['ffmpeg','-v','error','-nostdin','-i',str(path),'-map','0:a:0','-t',str(MAX_SECONDS),'-ac','1','-ar',str(SR),'-f','f32le','-'],120)
    y = np.frombuffer(raw, dtype='<f4').copy()
    if len(y) < SR//2 or len(y)>SR*MAX_SECONDS or not np.isfinite(y).all():
        raise ValueError('invalid decoded signal')
    return y


def measure(path):
    import numpy as np
    import librosa
    meta = probe(path)
    y = decode(path)
    seconds = len(y)/SR
    rms = float(np.sqrt(np.mean(y.astype(np.float64)**2)))
    peak = float(np.max(np.abs(y)))
    out = {'profile':PROFILE,'provenance':{'ffmpeg':command(['ffmpeg','-version']).decode().splitlines()[0], 'librosa':importlib.metadata.version('librosa'),'numpy':importlib.metadata.version('numpy'),'scipy':importlib.metadata.version('scipy')},'source_audio':meta,'decoded_seconds':seconds,'analysis_sample_rate':SR,'rms_linear':rms,'peak_linear':peak,'near_full_scale_fraction':float(np.mean(np.abs(y)>=.999)),'status':'OBSERVATION_ONLY','pitch_class_distribution':None,'tempo_candidate_bpm':None,'tonal_candidates':None,'segments':[], 'limitations':['mono downmix; no stereo or mix/master inference','mixed audio; no reliable vocal melody or lyrics','tempo/key estimates are candidates, not facts','no cultural or genre inference from a single file']}
    if rms < 1e-5:
        out['signal_quality']='NEAR_SILENCE'; return out
    hop=512
    S = np.abs(librosa.stft(y,n_fft=2048,hop_length=hop))
    power = S**2
    chroma=librosa.feature.chroma_stft(S=power,sr=SR,hop_length=hop)
    mean=chroma.mean(axis=1); total=float(mean.sum())
    if total>0:
        dist=mean/total
        out['pitch_class_distribution']=[round(float(v),7) for v in dist]
        # Profile correlation is a ranking only; western 12-TET approximation.
        major=np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88]); minor=np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
        labels=[]
        if np.std(dist)>1e-9:
            for mode,prof in [('major',major),('minor',minor)]:
                for k in range(12):
                    labels.append({'tonic_pc':k,'mode':mode,'correlation':round(float(np.corrcoef(dist,np.roll(prof,k))[0,1]),6)})
            out['tonal_candidates']=sorted(labels,key=lambda v:v['correlation'],reverse=True)[:3]
    onset=librosa.onset.onset_strength(y=y,sr=SR,hop_length=hop)
    if seconds>=8 and float(np.std(onset))>1e-4:
        bpm=float(np.asarray(librosa.feature.tempo(onset_envelope=onset,sr=SR,hop_length=hop)).reshape(-1)[0])
        if math.isfinite(bpm) and 20<=bpm<=300:
            out['tempo_candidate_bpm']=bpm
    centroid=librosa.feature.spectral_centroid(S=S,sr=SR)[0]
    frames_per_seg=round(8*SR/hop)
    for start in range(0,S.shape[1],frames_per_seg):
        stop=min(start+frames_per_seg,S.shape[1]); t0=start*hop/SR; t1=min(seconds,stop*hop/SR)
        if t1<=t0: continue
        vals=chroma[:,start:stop].mean(axis=1); total=float(vals.sum())
        out['segments'].append({'start_s':round(t0,4),'end_s':round(t1,4),'spectral_centroid_hz_mean':round(float(centroid[start:stop].mean()),4),'chroma_distribution':[round(float(v/total),7) for v in vals] if total>0 else None})
    out['signal_quality']='ANALYZED'; return out


def connect(path):
    p=pathlib.Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(p,timeout=30); c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA foreign_keys=ON')
    c.executescript('''CREATE TABLE IF NOT EXISTS observations (sha256 TEXT NOT NULL, profile TEXT NOT NULL, result TEXT NOT NULL, PRIMARY KEY (sha256,profile)); CREATE TABLE IF NOT EXISTS sources (source_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, profile TEXT NOT NULL, FOREIGN KEY(sha256,profile) REFERENCES observations(sha256,profile)); CREATE TABLE IF NOT EXISTS attempts(source_id TEXT PRIMARY KEY,status TEXT NOT NULL,error_code TEXT,updated REAL NOT NULL);''')
    return c


def analyze(path,source_id,db):
    p=pathlib.Path(path)
    try:
        if p.stat().st_size>MAX_BYTES: raise ValueError('file size outside profile')
        h=digest(p)
        hit=db.execute('SELECT result FROM observations WHERE sha256=? AND profile=?',(h,PROFILE)).fetchone()
        result=json.loads(hit[0]) if hit else measure(p)
        data=json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':'),sort_keys=True)
        with db:
            db.execute('INSERT OR IGNORE INTO observations VALUES(?,?,?)',(h,PROFILE,data))
            db.execute('INSERT INTO sources VALUES(?,?,?) ON CONFLICT(source_id) DO UPDATE SET sha256=excluded.sha256,profile=excluded.profile',(source_id,h,PROFILE))
            db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?,?)',(source_id,'DONE',None,time.time()))
        return 'REUSED_CONTENT' if hit else 'DONE'
    except Exception as exc:
        with db: db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?,?)',(source_id,'FAILED',type(exc).__name__,time.time()))
        raise


def inventory(remote,manifest):
    items=json.loads(command(['rclone','lsjson','-R','--files-only',remote],180))
    records=[]; seen=set()
    for x in items:
        p=x['Path']; size=x['Size']; ext=pathlib.PurePosixPath(p).suffix.lower()
        if ext not in AUDIO_EXT: continue
        if p.startswith('/') or '..' in pathlib.PurePosixPath(p).parts or any(ord(c)<32 for c in p): raise ValueError('unsafe remote path')
        if p in seen: raise ValueError('duplicate remote path')
        seen.add(p); records.append({'id':stable_hash(remote+'\0'+p+'\0'+str(size)+'\0'+str(x.get('ModTime',''))),'path':p,'size':size,'mtime':x.get('ModTime')})
    records.sort(key=lambda x:x['id'])
    manifest=pathlib.Path(manifest); manifest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=manifest.parent,delete=False,encoding='utf-8') as f:
        json.dump({'remote':remote,'profile':PROFILE,'total_files':len(items),'audio':records},f,ensure_ascii=False); name=f.name
    os.replace(name,manifest); print(json.dumps({'total_files':len(items),'audio_candidates':len(records),'audio_bytes':sum(x['size'] for x in records)}))


def gpu_idle():
    try:
        raw=command(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],10).decode().strip().splitlines()
        apps=command(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader,nounits'],10).decode().strip()
        return len(raw)==1 and not apps and all(int(v.strip())<=lim for v,lim in zip(raw[0].split(','),(512,5),strict=True))
    except Exception: return False


def night_open(date):
    now=datetime.now(ZoneInfo('Asia/Yangon'))
    return now.date().isoformat()==date and now.hour<6


def batch(manifest,db_path,work,limit,min_free_gib,night_date=None):
    m=json.loads(pathlib.Path(manifest).read_text()); assert m['profile']==PROFILE
    work=pathlib.Path(work); work.mkdir(parents=True,exist_ok=True); db=connect(db_path)
    stats=Counter(); selected=0
    # First pass: one track per directory, deterministic, broad pilot rather than a single album.
    groups={}
    for r in m['audio']: groups.setdefault(str(pathlib.PurePosixPath(r['path']).parent),[]).append(r)
    ordered=[]
    for i in range(max(map(len,groups.values()),default=0)):
        ordered.extend(g[i] for _,g in sorted(groups.items(),key=lambda kv:stable_hash(kv[0])) if i<len(g))
    for r in ordered:
        if selected>=limit: break
        if night_date and not night_open(night_date): stats['WINDOW_CLOSED']+=1; break
        if night_date and not gpu_idle(): stats['GPU_BUSY_OR_UNKNOWN']+=1; break
        if db.execute('SELECT 1 FROM sources WHERE source_id=? AND profile=?',(r['id'],PROFILE)).fetchone(): continue
        if shutil.disk_usage(work).free < min_free_gib*1024**3: stats['DISK_GUARD']+=1; break
        if r['size']<=0 or r['size']>MAX_BYTES: stats['OUT_OF_PROFILE']+=1; continue
        selected+=1
        try:
            with tempfile.TemporaryDirectory(prefix='track-',dir=work) as td:
                dst=pathlib.Path(td)/('track'+pathlib.PurePosixPath(r['path']).suffix.lower())
                command(['rclone','copyto','--no-traverse','--retries','1','--low-level-retries','1',m['remote'].rstrip('/')+'/'+r['path'],str(dst)],180)
                if dst.stat().st_size!=r['size']: raise ValueError('source size mismatch')
                stats[analyze(dst,r['id'],db)]+=1
        except Exception as e:
            with db: db.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?,?)',(r['id'],'FAILED',type(e).__name__,time.time()))
            stats['FAILED']+=1
        print(json.dumps({'attempt':selected,'counts':dict(stats)}),flush=True)
    db.close(); print(json.dumps({'profile':PROFILE,'selected':selected,'counts':dict(stats),'status':'PAUSED' if any(stats[k] for k in ('DISK_GUARD','WINDOW_CLOSED','GPU_BUSY_OR_UNKNOWN')) else ('COMPLETE_WITH_ERRORS' if stats['FAILED'] else 'BOUNDED_BATCH_FINISHED')}))
    return int(bool(stats['FAILED'] or stats['DISK_GUARD'] or stats['WINDOW_CLOSED'] or stats['GPU_BUSY_OR_UNKNOWN']))


def main():
    os.umask(0o077); a=argparse.ArgumentParser(); s=a.add_subparsers(dest='action',required=True)
    i=s.add_parser('inventory'); i.add_argument('--remote',required=True); i.add_argument('--manifest',required=True)
    b=s.add_parser('batch'); b.add_argument('--manifest',required=True); b.add_argument('--db',required=True); b.add_argument('--work',required=True); b.add_argument('--limit',type=int,default=30); b.add_argument('--min-free-gib',type=float,default=8); b.add_argument('--night-date')
    q=s.add_parser('analyze'); q.add_argument('file'); q.add_argument('--source-id',required=True); q.add_argument('--db',required=True)
    x=a.parse_args()
    if x.action=='inventory': inventory(x.remote,x.manifest)
    elif x.action=='batch':
        if not 1<=x.limit<=50 or x.min_free_gib<1: a.error('batch bound outside pilot')
        raise SystemExit(batch(x.manifest,x.db,x.work,x.limit,x.min_free_gib,x.night_date))
    else:
        db=connect(x.db); print(analyze(x.file,x.source_id,db)); db.close()

if __name__=='__main__': main()
