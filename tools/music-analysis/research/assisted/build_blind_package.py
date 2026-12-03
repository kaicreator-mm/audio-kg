"""Create separate local prediction-blind package for the exact 12-unit cohort.
No candidate input or model execution. No transfer. Original freeze unchanged.
"""
import argparse,hashlib,json,os,pathlib,sys,zipfile
from resolve_scope import MANIFEST,FREEZE,read_pinned,resolve,require
P=pathlib.Path
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for n in ('root','scope','research','out'):p.add_argument('--'+n,type=P,required=True)
    p.add_argument('--scope-pin',required=True);p.add_argument('--html-pin',required=True);a=p.parse_args()
    sys.path.insert(0,str(a.research))
    from blind_authoring import template,validate
    b=a.root/'operator/reference-clips-204';f=a.root/'operator/research-203/reference-freeze'
    receipt=read_pinned(f/'receipt.private.json',FREEZE);mapping=read_pinned(f/'mapping.private.json',receipt['file_sha256']['mapping.private.json'])
    manifest=read_pinned(b/'blind-manifest.private.json',MANIFEST);scope=read_pinned(a.scope,a.scope_pin)
    require(scope==resolve(mapping,manifest,MANIFEST),'development scope')
    held={x['unit'] for x in mapping if x['partition']=='prospective-evaluation-three'}
    require(len(held)==12 and not held.intersection(scope['units']) and len(held|set(scope['units']))==44,'blind split')
    subset=dict(status=manifest['status'],units=sorted((x for x in manifest['units'] if x['unit'] in held),key=lambda x:x['unit']))
    mb=canon(subset);pin=sha(mb)
    units={x['unit']:x['clip_sha256'] for x in subset['units']}
    drafts={r:template(units,pin,r) for r in ('lyrics','music')}
    for role,d in drafts.items():
        result=validate(d,units,pin,role)
        require(result['claimed_listened_units']==0 and result['acceptedClaims']==0,'blank draft')
    html=(a.research/'blind-workbench.html').read_bytes();require(sha(html)==a.html_pin,'HTML pin')
    require(a.out.parent.is_dir() and not a.out.parent.stat().st_mode&0o077 and not a.out.exists(),'private fresh output')
    items={'blind-workbench.html':html,'blind-manifest.private.json':mb,'lyrics-draft.private.json':canon(drafts['lyrics']),'music-draft.private.json':canon(drafts['music']),'README.txt':('Independent blind annotation only. Do not open assisted candidate files, share predictions, or use AI assistance. This cohort is not a pristine unseen benchmark. Open blind-workbench.html offline. Replace default manifest pin with '+pin+'; select the manifest, a fresh role draft, and all 12 WAVs. Each independent qualified author uses a separate copy. Export and adjudicate before prediction reveal. No transfer without owner authorization.').encode()}
    with zipfile.ZipFile(a.out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for n,data in items.items():z.writestr(n,data)
        for u,h in units.items():
            w=b/'clips'/(u+'.wav')
            require(w.is_file() and not w.is_symlink() and not w.stat().st_mode&0o077,'private clip')
            raw=w.read_bytes();require(sha(raw)==h,'clip pin');z.writestr('clips/'+u+'.wav',raw)
    with zipfile.ZipFile(a.out) as z:
        require(len(z.namelist())==len(set(z.namelist()))==17 and z.testzip() is None,'archive integrity')
        require(all(sha(z.read(n))==sha(data) for n,data in items.items()),'metadata bytes')
        require(all(sha(z.read('clips/'+u+'.wav'))==h for u,h in units.items()),'WAV bytes')
    print(json.dumps(dict(status='PRIVATE_BLIND_AUTHOR_PACKAGE_ONLY',entries=17,clips=12,tracks=3,manifest_sha256=pin,parent_manifest_sha256=MANIFEST,zip_sha256=sha(a.out.read_bytes()),zip_bytes=a.out.stat().st_size,development_clips=0,prediction_files=0,external_transfer=False,acceptedClaims=0),sort_keys=True))
if __name__=='__main__':main()
