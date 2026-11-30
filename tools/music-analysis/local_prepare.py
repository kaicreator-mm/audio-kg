"""Local-disk catalog and bounded content selection. No download, decoder or inference."""
import argparse,fcntl,json,os,pathlib,tempfile
from resume_completed import load_runtime,EXECUTION_MANIFEST,snapshot_json,valid_hash,digest
P=pathlib.Path

def pinned(path,sha):
    if not valid_hash(sha):raise ValueError('full SHA256 pin required')
    actual,obj=snapshot_json(path)
    if actual!=sha:raise ValueError('input pin drift')
    return obj

def select(u,local,profile,inventory,ids,known,guard):
    if not isinstance(ids,list) or not 1<=len(ids)<=50 or any(not valid_hash(i) for i in ids) or len(set(ids))!=len(ids):
        raise ValueError('select 1–50 distinct explicit source IDs')
    if not isinstance(known,list) or len(known)>100000 or any(not valid_hash(h) for h in known) or len(set(known))!=len(known):
        raise ValueError('known content history must be an explicit distinct SHA256 array')
    if not isinstance(inventory,dict) or set(inventory)!={'profile','remote','audio'} or not isinstance(inventory['audio'],list) or len(inventory['audio'])>local.MAX_ENTRIES:
        raise ValueError('inventory schema/budget')
    rows=u.validated_manifest(inventory,profile)
    by={r['id']:r for r in rows}
    if not set(ids)<=set(by):raise ValueError('unknown selected source')
    manifest={'profile':inventory['profile'],'remote':inventory['remote'],'audio':[by[i] for i in ids]}
    selected=u.validated_manifest(manifest,profile);expected={};seen=set(known)
    for r in selected:
        guard()
        h=local.read_record(profile,r)
        if h in seen:raise ValueError('duplicate content in current/known selection')
        seen.add(h);expected[r['id']]=h
        guard()
    return manifest,expected

def private_root(root,source):
    if not root.is_dir() or root.stat().st_mode&0o077 or root==source or root.is_relative_to(source) or source.is_relative_to(root):
        raise ValueError('private output and music source trees must be disjoint')

def fresh_output(root,name):
    out=P(name)
    if not out.is_absolute() or out.parent.resolve()!=root or out.exists() or out.is_symlink():raise ValueError('fresh output under private root required')
    return root/out.name

def canonical(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))

def publish(root,out,files,receipt):
    if out.parent!=root or out.exists() or out.is_symlink():raise ValueError('fresh output required')
    with tempfile.TemporaryDirectory(prefix='local-prepare-',dir=root) as tmp:
        bundle=P(tmp)/'bundle';bundle.mkdir(mode=0o700)
        for name,value in files.items():
            with (bundle/name).open('x') as f:f.write(canonical(value))
        receipt=receipt|{'file_sha256':{n:digest(bundle/n) for n in files},'acceptedClaims':0}
        with (bundle/'receipt.private.json').open('x') as f:f.write(canonical(receipt))
        if out.exists() or out.is_symlink():raise ValueError('output appeared')
        bundle.rename(out)
    return receipt

def main():
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for n in ('runtime','profile','profile-sha256','root','out','date'):a.add_argument('--'+n,required=True)
    sub=a.add_subparsers(dest='action',required=True)
    c=sub.add_parser('inventory');c.add_argument('--max-entries',type=int,default=100000)
    c=sub.add_parser('select')
    for n in ('inventory','inventory-sha256','ids','ids-sha256','known','known-sha256'):c.add_argument('--'+n,required=True)
    x=a.parse_args()
    rt=P(x.runtime).resolve()
    if digest(rt/'SHA256SUMS')!=EXECUTION_MANIFEST:raise ValueError('exact local-capable runtime required')
    u=load_runtime(rt);import local_source as local
    path=P(x.profile).resolve();profile=u.lp.validate(pinned(path,x.profile_sha256))
    source=local.root_path(profile);root=P(x.root).resolve();private_root(root,source);out=fresh_output(root,x.out)
    pins={path:x.profile_sha256};data={}
    if x.action=='select':
        for n in ('inventory','ids','known'):
            p=P(getattr(x,n)).resolve();h=getattr(x,n+'_sha256');data[n]=pinned(p,h);pins[p]=h
    def guard():
        u.guard(root,x.date,False,profile)
        if any(digest(p)!=h for p,h in pins.items()):raise ValueError('input pin drift')
    with (root/'manual-full.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);guard()
        if x.action=='inventory':
            inv,counts=local.inventory(profile,x.max_entries);guard()
            receipt=publish(root,out,{'inventory.private.json':inv},{'status':'LOCAL_METADATA_ONLY','profile_sha256':x.profile_sha256,'runtime_manifest':EXECUTION_MANIFEST,'counts':counts})
        else:
            m,h=select(u,local,profile,data['inventory'],data['ids'],data['known'],guard);guard()
            receipt=publish(root,out,{'manifest.private.json':m,'expected.private.json':h},{'status':'LOCAL_SELECTED_HASHED_NOT_INFERENCE_ADMISSION','profile_sha256':x.profile_sha256,'inventory_sha256':x.inventory_sha256,'ids_sha256':x.ids_sha256,'known_sha256':x.known_sha256,'runtime_manifest':EXECUTION_MANIFEST,'selected_sources':len(h)})
    print(json.dumps({'status':receipt['status'],'receipt_sha256':digest(out/'receipt.private.json'),'counts':receipt.get('counts',{'selected_sources':receipt.get('selected_sources')})},sort_keys=True))
if __name__=='__main__':main()
