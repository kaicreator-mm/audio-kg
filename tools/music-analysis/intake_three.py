"""Private exact-three Drive download-only intake, derived from #190. External rights/admission required.
No inference, audio decoding, model use, inventory refresh or KG writes."""
import argparse,fcntl,hashlib,json,os,pathlib,tempfile,re
from datetime import date,datetime
from zoneinfo import ZoneInfo
from resume_completed import load_runtime,EXECUTION_MANIFEST,valid_hash,snapshot_json,digest
P=pathlib.Path

def pinned(path,sha):
    if not valid_hash(sha):raise ValueError('full SHA256 required')
    actual,value=snapshot_json(path)
    if actual!=sha:raise ValueError('input pin drift')
    return value

def require_day(day,profile,now=None):
    if not isinstance(day,str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',day):
        raise ValueError('canonical nonempty intake date required')
    try:parsed=date.fromisoformat(day)
    except ValueError:raise ValueError('invalid intake calendar date') from None
    zone=ZoneInfo(profile['timezone'])
    current=(now or datetime.now(zone)).astimezone(zone)
    if parsed!=current.date():raise ValueError('intake date is not current in profile timezone')
    if not profile['start_hour']<=current.hour<profile['end_hour']:raise ValueError('intake window closed')

def validate_scope(u,profile,proposal,history,rights,profile_sha,proposal_sha,history_sha,review_sha):
    if not all(valid_hash(x) for x in (profile_sha,proposal_sha,history_sha,review_sha)):raise ValueError('missing independent scope pins')
    profile=u.lp.validate(profile)
    if not isinstance(proposal,dict) or set(proposal)!={'status','inventory_sha256','selected','rights','expected_content'} or proposal['status']!='METADATA_PROPOSAL_ONLY_NO_INTAKE_AUTHORITY' or proposal['expected_content'] is not None or not valid_hash(proposal['inventory_sha256']):raise ValueError('invalid frozen metadata proposal')
    selected=proposal['selected']
    if not isinstance(selected,list) or len(selected)!=3:raise ValueError('exact three selected records required')
    if any(not isinstance(r,dict) or type(r.get('size'))!=int or not 0<r['size']<=64*1024**2 for r in selected):raise ValueError('bounded selected sizes')
    manifest={'profile':'music-acoustic-v2','remote':profile['remote'],'audio':selected}
    ordered=u.validated_manifest(manifest,profile)
    ids={r['id'] for r in ordered}
    if len(ids)!=3 or not isinstance(history,dict) or len(history)!=8 or any(not valid_hash(k) or not valid_hash(v) for k,v in history.items()) or len(set(history.values()))!=8 or ids&set(history):raise ValueError('source/history selection drift')
    if not isinstance(rights,dict) or set(rights)!={'format','purpose','profile_sha256','proposal_sha256','history_sha256','review_receipt_sha256','sources'} or rights['format']!='private-source-rights-scope/2' or rights['purpose']!='DOWNLOAD_ONLY_HASH_INTAKE' or rights['profile_sha256']!=profile_sha or rights['proposal_sha256']!=proposal_sha or rights['history_sha256']!=history_sha or rights['review_receipt_sha256']!=review_sha:raise ValueError('scope binding mismatch')
    entries=rights['sources']
    if not isinstance(entries,dict) or set(entries)!=ids:raise ValueError('missing or extra rights records')
    for value in entries.values():
        if not isinstance(value,dict) or set(value)!={'decision','evidence_sha256','provider_id','observed_version','provider_revision_id','provider_md5'} or value['decision']!='AUTHORIZED_PRIVATE_HASH_INTAKE' or not valid_hash(value['evidence_sha256']) or not isinstance(value['provider_id'],str) or not value['provider_id'].strip() or not isinstance(value['observed_version'],str) or not value['observed_version'].strip():raise ValueError('source rights/identity record not bound')
        if not isinstance(value['provider_revision_id'],str) or not value['provider_revision_id'].strip() or not isinstance(value['provider_md5'],str) or not re.fullmatch(r'[0-9a-f]{32}',value['provider_md5']):raise ValueError('provider revision/checksum missing')
    if len({v['provider_id'] for v in entries.values()})!=3:raise ValueError('duplicate provider object')
    if not profile['remote'].startswith('bba_gdrive:Music/MM/audio') or profile['remote']!='bba_gdrive:Music/MM/audio':raise ValueError('Drive pilot scope only')
    return profile,manifest,ordered

def verify_provider_stat(record,authority,actual):
    if not isinstance(actual,dict) or actual.get('IsDir') is not False or actual.get('Size')!=record['size'] or actual.get('ID')!=authority['provider_id'] or actual.get('ModTime')!=record['mtime'] or authority['observed_version']!=record['mtime']:
        raise ValueError('Drive object identity/observed metadata drift')
    if not isinstance(actual.get('Hashes'),dict) or actual['Hashes'].get('md5')!=authority['provider_md5']:raise ValueError('Drive provider checksum drift')

def collect(ordered,history,root,guard,download,authorities=None):
    """All-or-nothing hash map. No retained audio; no success output on failure."""
    known=set(history.values());expected={}
    for r in ordered:
        guard()
        with tempfile.TemporaryDirectory(prefix='intake-track-',dir=root) as d:
            path=P(d)/'source'
            download(r,path)
            if path.is_symlink() or not path.is_file() or path.stat().st_size!=r['size']:raise ValueError('intake size drift')
            h=hashlib.sha256();md5=hashlib.md5(usedforsecurity=False)
            with path.open('rb') as f:
                for part in iter(lambda:f.read(1024*1024),b''):
                    h.update(part);md5.update(part)
            if authorities is not None and md5.hexdigest()!=authorities[r['id']]['provider_md5']:raise ValueError('retrieved bytes disagree with provider MD5')
            h=h.hexdigest()
            if h in known:raise ValueError('duplicate content against current/history selection')
            known.add(h);expected[r['id']]=h
        guard()
    if len(expected)!=len(ordered):raise ValueError('incomplete intake')
    return expected

def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))

def publish(root,output,manifest,expected,pins):
    # Trusted private operator; fresh output and same-filesystem staging only.
    if output.parent!=root or output.exists() or output.is_symlink():raise ValueError('fresh output required under private root')
    with tempfile.TemporaryDirectory(prefix='intake-publication-',dir=root) as d:
        p=P(d);bundle=p/'bundle';bundle.mkdir(mode=0o700)
        files={'manifest.private.json':manifest,'expected.private.json':expected}
        for name,data in files.items():
            with (bundle/name).open('x') as f:f.write(canonical(data))
        receipt={'status':'INTAKE_HASHED_NOT_INFERENCE_ADMISSION','selected_sources':len(expected),'pins':pins,'output_hashes':{name:digest(bundle/name) for name in files},'acceptedClaims':0}
        with (bundle/'receipt.private.json').open('x') as f:f.write(canonical(receipt))
        if output.exists() or output.is_symlink():raise ValueError('output appeared')
        bundle.rename(output)
    return receipt

def main():
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for n in ('runtime','profile','proposal','history','rights','profile-sha256','proposal-sha256','history-sha256','rights-sha256','review-receipt-sha256','root','out','date'):a.add_argument('--'+n,required=True)
    x=a.parse_args()
    rt=P(x.runtime).resolve()
    if digest(rt/'SHA256SUMS')!=EXECUTION_MANIFEST:raise ValueError('exact successor runtime required')
    u=load_runtime(rt)
    paths={n:P(getattr(x,n)).resolve() for n in ('profile','proposal','history','rights')}
    pins={n:getattr(x,n+'_sha256') for n in paths}
    data={n:pinned(p,pins[n]) for n,p in paths.items()}
    profile,manifest,ordered=validate_scope(u,data['profile'],data['proposal'],data['history'],data['rights'],pins['profile'],pins['proposal'],pins['history'],x.review_receipt_sha256)
    require_day(x.date,profile)
    root=P(x.root).resolve();out=P(x.out)
    if not root.is_dir() or root.stat().st_mode&0o077 or not out.is_absolute() or out.parent.resolve()!=root or out.exists() or out.is_symlink():raise ValueError('fresh output under existing private root required')
    out=root/out.name
    def guard():
        require_day(x.date,profile)
        u.guard(root,x.date,False,profile)
        if any(digest(p)!=pins[n] for n,p in paths.items()):raise ValueError('input changed during intake')
    def download(r,path):
        remote=profile['remote'].rstrip('/')+'/'+r['path']
        authority=data['rights']['sources'][r['id']]
        def stat_check():
            actual=u.strict_json(u.run(['rclone','lsjson','--stat','--hash-type','MD5','--retries','1','--low-level-retries','1',remote],60))
            verify_provider_stat(r,authority,actual)
        guard()
        stat_check()
        guard()
        u.run(['rclone','copyto','--no-traverse','--retries','1','--low-level-retries','1','--max-transfer',str(64*1024**2),'--cutoff-mode','HARD',remote,path],180)
        guard()
        stat_check()
        guard()
    # Same common lock as A0; no concurrent source acquisition in this private project.
    with (root/'manual-full.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        guard()
        expected=collect(ordered,data['history'],root,guard,download,data['rights']['sources'])
        guard()
        receipt=publish(root,out,manifest,expected,pins|{'review_receipt':x.review_receipt_sha256,'runtime_manifest':EXECUTION_MANIFEST,'identity_limitation':'PROVIDER_ID_MTIME_SIZE_MD5_AND_RETRIEVED_BYTES_VERIFIED; EXTERNAL_CURRENT_REVISION_RECHECK_REQUIRED_BEFORE_ADOPTION; SHA256_FROZEN_AT_INTAKE'})
    print(json.dumps({'status':receipt['status'],'selected_sources':receipt['selected_sources'],'receipt_sha256':digest(out/'receipt.private.json')},sort_keys=True))
if __name__=='__main__':main()
