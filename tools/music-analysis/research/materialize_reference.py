"""#204 exact private reference materialization; external revision rechecks mandatory."""
import argparse,collections,fcntl,hashlib,json,os,pathlib,shutil,subprocess,tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
from reference_clip_export import export,sha,FFMPEG_SHA
from paired_contracts import check,digest
P=pathlib.Path
FFPROBE='a6dac1e9e8631e04075d06854cc4069308aec279bb04683b4a0bca5e4f54b2fe'
def pinned(p,h):
    check(digest(h) and sha(p)==h,'pin drift')
    return json.loads(p.read_text())
def select(root,scope):
    d={n:pinned(root/n,h) for n,h in scope['pins'].items()}
    rows=[];seen=set()
    for m,e,n,plan in (
      ('two.private.json','expected.private.json',2,'ab497f729f8aa930054f74e1ec5e99d72f31247bac0e21dcc17d3550565097fc'),
      ('a1-owner-pilot-intake/manifest.private.json','a1-owner-pilot-intake/expected.private.json',6,'50af7f08a23682281e85517174072fc680611bd864edff433250225b69f5fc55'),
      ('a1-three-intake-201/manifest.private.json','a1-three-intake-201/expected.private.json',3,'50af7f08a23682281e85517174072fc680611bd864edff433250225b69f5fc55')):
        manifest,expected=d[m],d[e]
        check(manifest['remote']=='bba_gdrive:Music/MM/audio' and len(manifest['audio'])==len(expected)==n and {v['id'] for v in manifest['audio']}==set(expected),'cohort')
        for v in manifest['audio']:
            h=expected[v['id']];path=pathlib.PurePosixPath(v['path'])
            check(digest(h) and h not in seen and digest(v['id']) and not path.is_absolute() and '..' not in path.parts and str(path)==v['path'] and type(v['size']) is int and 0<v['size']<=64*1024**2,'source')
            seen.add(h);rows.append(v|{'content_sha':h,'plan':plan,'remote':manifest['remote']})
    maps=d['operator/research-203/reference-freeze/mapping.private.json']
    blind=d['operator/research-203/reference-freeze/blind-queue.private.json']
    check(len(rows)==len(seen)==11 and len(maps)==len(blind)==44 and len({v['unit'] for v in maps})==44 and {v['unit'] for v in maps}=={v['unit'] for v in blind} and {v['content_sha'] for v in maps}==seen,'freeze')
    by=collections.defaultdict(list)
    for v in maps:by[v['content_sha']].append(v)
    stats={v['source_id']:v for v in d['operator/reference-preflight-204/stat.private.json']}
    check(set(stats)=={r['id'] for r in rows},'stat scope')
    for r in rows:
        units=sorted(by[r['content_sha']],key=lambda u:u['start_ms'])
        check(len(units)==4 and all(u['source_plan']==r['plan'] for u in units),'plan')
        r['units']=[{k:u[k] for k in ('unit','start_ms','end_ms')} for u in units]
        s=stats[r['id']]
        check(s['content_sha']==r['content_sha'] and s['size']==r['size'] and s['mtime']==r['mtime'],'stat binding')
        r['stat']=s
    return rows,d['profile.private.json']
def live_stat(r):
    a=json.loads(subprocess.check_output(['rclone','lsjson','--stat','--hash-type','MD5','--retries','1','--low-level-retries','1',r['remote']+'/'+r['path']],timeout=60))
    s=r['stat']
    check(a['IsDir'] is False and a['ID']==s['provider_id'] and a['Size']==s['size'] and a['ModTime']==s['mtime'] and a['Hashes']['md5']==s['provider_md5'],'provider drift')
def main():
    os.umask(0o077);p=argparse.ArgumentParser()
    p.add_argument('--root',type=P,required=True);p.add_argument('--scope-sha256',required=True);p.add_argument('--fresh-revisions-sha256',required=True);p.add_argument('--date',required=True);p.add_argument('--mode',choices=['verify','materialize'],required=True)
    x=p.parse_args();root=x.root.resolve();a=root/'operator/reference-authority-204'
    scope=pinned(a/'scope.private.json',x.scope_sha256)
    check(scope['scope']=={'contents':11,'units':44,'seconds_per_unit':20,'private_only':True},'scope')
    review=pinned(a/'review.private.json',scope['review_sha256'])
    check(review['id']==7280657996 and 'REFERENCE_CLIP_MATERIALIZATION=ADMITTED_CONDITIONAL_EXACT_SCOPE' in review['body'],'review')
    pinned(a/'prior-authority.private.json',scope['prior_authority_sha256'])
    revs=pinned(a/'pre-revisions.private.json',scope['pre_revisions_sha256'])
    fresh=pinned(a/'fresh-revisions.private.json',x.fresh_revisions_sha256)
    rows,profile=select(root,scope)
    check(fresh==revs and len(revs)==11 and {v['provider_id'] for v in revs}=={r['stat']['provider_id'] for r in rows},'revision scope')
    ffmpeg=P(shutil.which('ffmpeg')).resolve();ffprobe=P(shutil.which('ffprobe')).resolve()
    check(sha(ffmpeg)==scope['ffmpeg_sha256']==FFMPEG_SHA and sha(ffprobe)==scope['ffprobe_sha256']==FFPROBE,'tools')
    out=a/'pending-clips'
    check(root.stat().st_mode&0o077==0 and a.stat().st_mode&0o077==0 and not out.exists() and not out.is_symlink(),'private root')
    def guard():
        now=datetime.now(ZoneInfo(profile['timezone']))
        check(x.date==now.date().isoformat() and profile['start_hour']<=now.hour<profile['end_hour'],'window')
        check(shutil.disk_usage(root).free>=12*1024**3,'disk')
        check(sha(a/'scope.private.json')==x.scope_sha256 and sha(a/'fresh-revisions.private.json')==x.fresh_revisions_sha256 and all(sha(root/n)==h for n,h in scope['pins'].items()),'scope drift')
        for name,k in [('review.private.json','review_sha256'),('prior-authority.private.json','prior_authority_sha256'),('pre-revisions.private.json','pre_revisions_sha256')]:check(sha(a/name)==scope[k],'authority drift')
    guard()
    if x.mode=='verify':
        print(json.dumps({'status':'OFFLINE_SCOPE_VERIFIED','tracks':len(rows),'units':sum(len(r['units']) for r in rows),'bytes':sum(r['size'] for r in rows)}));return
    with (root/'manual-full.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);guard()
        with tempfile.TemporaryDirectory(prefix='reference-work-',dir=a) as td:
            t=P(td);items=[]
            for i,r in enumerate(rows):
                guard();live_stat(r);guard()
                dest=t/str(i)
                subprocess.run(['rclone','copyto','--no-traverse','--retries','1','--low-level-retries','1','--max-transfer',str(64*1024**2),'--cutoff-mode','HARD',r['remote']+'/'+r['path'],str(dest)],capture_output=True,check=True,timeout=180)
                check(dest.is_file() and not dest.is_symlink() and dest.stat().st_size==r['size'] and sha(dest)==r['content_sha'],'original bytes')
                with dest.open('rb') as f:check(hashlib.file_digest(f,'md5').hexdigest()==r['stat']['provider_md5'],'md5')
                guard();live_stat(r);items.append({'source':str(dest),'content_sha':r['content_sha'],'units':r['units']})
                print('SOURCE_HASH_VERIFIED',i+1,flush=True)
            guard();stage=t/'bundle';receipt=export(items,stage,ffmpeg,ffprobe,guard)
            for r in rows:guard();live_stat(r)
            guard();check(sha(ffprobe)==FFPROBE and not out.exists(),'final pin/output')
            for item in items:P(item['source']).unlink()
            stage.rename(out)
        check(not P(td).exists(),'cleanup')
    print(json.dumps({'status':'PRIVATE_PENDING_POST_REVISION_CHECK','tracks':11,'units':44,'clip_bytes_receipt_sha256':receipt,'source_scope_sha256':x.scope_sha256,'fresh_revisions_sha256':x.fresh_revisions_sha256,'raw_originals_retained':False},sort_keys=True))
if __name__=='__main__':main()
