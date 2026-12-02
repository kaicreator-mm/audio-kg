"""Fetch the exact original bytes of admitted real contents into a private
source root for a stage-major plan.

One bounded use under a formal admission. For each selected content, in the
admission's order: the provider object is stat'ed and must equal the frozen
private evidence (object id, size, modification time, MD5) held by the
accepted reference scope; at most 64 MiB is copied; the SHA256 of the
retrieved bytes must equal the admitted content hash and their MD5 the
provider's; the object is stat'ed again. The bytes are kept under an opaque
name with their container suffix and the temporary download is removed. No
listing of the remote, no other object, no decoding, no GPU. Prints opaque
ids and counts only.

The provider revision (Drive revisions.list) cannot be read from here: when
an admission requires that external recheck, it is a separate step by an
authorized operator, before and after this transfer.
"""
import argparse,fcntl,hashlib,json,os,pathlib,shutil,subprocess,tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
import stage_major_admitted
from materialize_reference import live_stat,pinned,select
from stage_major import read_json,require,sha,ishash
P=pathlib.Path
SELECTION='akg-admitted-selection/1'
def selection(sel,admission):
    """The admitted contents of one batch, in the order that gives track ids."""
    require(isinstance(sel,dict) and set(sel)=={'format','contents'} and sel['format']==SELECTION and isinstance(sel['contents'],list),'selection')
    c=sel['contents']
    require(1<=len(c)<=admission['max_tracks'] and all(ishash(x) for x in c) and len(set(c))==len(c) and set(c)<=set(admission['expected']),'selection is not within the admission')
    return c
def suffix_of(path):
    s=P(path).suffix.lower();require(s in stage_major_admitted.AUDIO_EXT,'container suffix');return s
def fetch_one(row,dest):
    """One object: stat, bounded copy, byte checks, stat again. Returns nothing."""
    live_stat(row)
    subprocess.run(['rclone','copyto','--no-traverse','--retries','1','--low-level-retries','1','--max-transfer',str(64*1024**2),'--cutoff-mode','HARD',row['remote']+'/'+row['path'],str(dest)],capture_output=True,check=True,timeout=180)
    require(dest.is_file() and not dest.is_symlink() and dest.stat().st_size==row['size'] and sha(dest)==row['content_sha'],'original bytes')
    with dest.open('rb') as f:require(hashlib.file_digest(f,'md5').hexdigest()==row['stat']['provider_md5'],'md5')
    live_stat(row)
def main():
    os.umask(0o077);p=argparse.ArgumentParser()
    p.add_argument('--root',type=P,required=True);p.add_argument('--scope-sha256',required=True);p.add_argument('--admission',type=P,required=True);p.add_argument('--admission-sha256',required=True)
    p.add_argument('--config-sha256',required=True);p.add_argument('--expect-head',required=True);p.add_argument('--expect-tree',required=True)
    p.add_argument('--selection',type=P,required=True);p.add_argument('--selection-sha256',required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--date',required=True);p.add_argument('--mode',choices=['verify','fetch'],required=True)
    x=p.parse_args();root=x.root.resolve();a=root/'operator/reference-authority-204'
    scope=pinned(a/'scope.private.json',x.scope_sha256)
    require(scope['scope']=={'contents':11,'units':44,'seconds_per_unit':20,'private_only':True},'scope')
    review=pinned(a/'review.private.json',scope['review_sha256']);require(review['id']==7280657996 and 'REFERENCE_CLIP_MATERIALIZATION=ADMITTED_CONDITIONAL_EXACT_SCOPE' in review['body'],'review')
    pinned(a/'prior-authority.private.json',scope['prior_authority_sha256'])
    admission=pinned(x.admission,x.admission_sha256);stage_major_admitted.check_receipt(admission,x.config_sha256,x.expect_head,x.expect_tree)   # the admission must be for this code and config
    contents=selection(pinned(x.selection,x.selection_sha256),admission)
    rows,profile=select(root,scope);by={r['content_sha']:r for r in rows}
    require(set(contents)<=set(by),'selection is not among the admitted contents');picked=[by[h] for h in contents]   # KeyError would hide which check failed
    out=x.out.resolve()
    def guard():
        now=datetime.now(ZoneInfo(profile['timezone']))
        require(x.date==now.date().isoformat() and profile['start_hour']<=now.hour<profile['end_hour'],'window')
        require(shutil.disk_usage(root).free>=12*1024**3,'disk')
        require(sha(a/'scope.private.json')==x.scope_sha256 and all(sha(root/n)==h for n,h in scope['pins'].items()),'scope drift')
        for name,k in [('review.private.json','review_sha256'),('prior-authority.private.json','prior_authority_sha256'),('pre-revisions.private.json','pre_revisions_sha256')]:require(sha(a/name)==scope[k],'authority drift')
        require(sha(x.admission)==x.admission_sha256 and sha(x.selection)==x.selection_sha256,'admission or selection drift')
    guard()
    if x.mode=='verify':
        print(json.dumps({'status':'OFFLINE_SCOPE_VERIFIED','tracks':len(picked),'bytes':sum(r['size'] for r in picked)}));return 0
    require(out.parent.is_dir() and out.parent.stat().st_mode&0o077==0 and not out.exists() and not out.is_symlink(),'fresh private output with private parent')
    with (root/'manual-full.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);guard();out.mkdir(mode=0o700);files=[]
        with tempfile.TemporaryDirectory(prefix='admitted-fetch-',dir=out) as td:
            t=P(td)
            for i,r in enumerate(picked,1):
                guard();dest=t/str(i);fetch_one(r,dest);guard()
                sid='admitted-%02d'%i;name=sid+suffix_of(r['path']);target=out/name
                with dest.open('rb') as fi,target.open('xb') as fo:
                    for b in iter(lambda:fi.read(1<<20),b''):fo.write(b)
                target.chmod(0o600);require(sha(target)==r['content_sha'] and target.stat().st_size==r['size'],'kept bytes');dest.unlink()
                files.append({'id':sid,'file':name,'sha256':r['content_sha'],'bytes':r['size']});print('SOURCE_HASH_VERIFIED',sid,flush=True)
            for r in picked:guard();live_stat(r)
            guard()
            (out/'manifest.json').write_bytes(json.dumps({'format':stage_major_admitted.FORMAT,'private':True,'admission':{'issue':admission['issue'],'comment_id':admission['comment_id']},'files':files},sort_keys=True,separators=(',',':')).encode())
        stage_major_admitted.verify(out,admission)
        require(not t.exists(),'cleanup')
    print(json.dumps({'status':'ADMITTED_SOURCES_FETCHED','tracks':len(files),'bytes':sum(f['bytes'] for f in files),'manifest_sha256':sha(out/'manifest.json'),'admission_sha256':x.admission_sha256,'selection_sha256':x.selection_sha256,'temporary_downloads_removed':True},sort_keys=True));return 0
if __name__=='__main__':raise SystemExit(main())
