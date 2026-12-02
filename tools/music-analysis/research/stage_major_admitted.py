"""Admitted real contents as sources of a stage-major plan.

A private root holding the exact original bytes of real songs that a formal
admission names. Nothing here is regenerated (real songs cannot be), nothing
is decoded and nothing is published: the root, its manifest and the admission
receipt stay on the authorized host. The manifest alone proves nothing; the
admission receipt does. It is pinned in the plan and must be issued for
exactly this code, this sealed config and these contents, so a run cannot
exceed what was admitted: other contents, more tracks, other code.
"""
import pathlib
from stage_major import ADMITTED_MAX,ishash,read_json,require,sha
P=pathlib.Path
FORMAT='stage-major-admitted-sources/1';RECEIPT='akg-stage-major-admission/1'
RECEIPT_KEYS={'format','repo','issue','comment_id','comment_sha256','expected','head','tree','config_sha256','max_tracks'}
AUDIO_EXT={'.mp3','.wav','.flac','.m4a','.ogg','.opus','.aac','.aiff'}   # the producer's accepted containers (acoustic.AUDIO_EXT); the suffix stays on the snapshot
def admitted_ids(n):return ['admitted-%02d'%i for i in range(1,n+1)]
def check_receipt(a,cfg_sha,head,tree):
    """The private canonical copy of one formal admission, bound to this run."""
    require(isinstance(a,dict) and set(a)==RECEIPT_KEYS and a['format']==RECEIPT and a['repo']=='kaicreator-mm/audio-kg','admission receipt')
    require(type(a['issue']) is int and a['issue']>0 and isinstance(a['comment_id'],str) and a['comment_id'].isdigit() and ishash(a['comment_sha256']),'admission comment')
    require(isinstance(a['expected'],list) and 1<=len(a['expected'])<=ADMITTED_MAX and all(ishash(x) for x in a['expected']) and len(set(a['expected']))==len(a['expected']),'admitted contents')
    require(a['head']==head and a['tree']==tree and a['config_sha256']==cfg_sha,'admission is not for this code and config')
    require(type(a['max_tracks']) is int and 1<=a['max_tracks']<=len(a['expected']),'admission track bound')
def verify(root,admission):
    """Every file must be the exact bytes of an admitted content, the root
    must hold nothing else, and the manifest must carry the admission's
    identity. Returns the manifest."""
    root=P(root).resolve()
    require(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0,'private admitted source root')
    m=read_json(root/'manifest.json')
    require(isinstance(m,dict) and set(m)=={'format','private','admission','files'} and m['format']==FORMAT and m['private'] is True,'admitted source manifest')
    require(m['admission']=={'issue':admission['issue'],'comment_id':admission['comment_id']},'admitted source manifest is not this admission')
    files=m['files']
    require(isinstance(files,list) and 1<=len(files)<=admission['max_tracks'] and [r.get('id') if isinstance(r,dict) else None for r in files]==admitted_ids(len(files)),'admitted track set/order')
    require(all(set(r)=={'id','file','sha256','bytes'} and ishash(r['sha256']) and isinstance(r['file'],str) and P(r['file']).name==r['file'] and r['file'].startswith(r['id']+'.') and P(r['file']).suffix in AUDIO_EXT and type(r['bytes']) is int and r['bytes']>0 for r in files),'admitted source rows')
    require(len({r['file'] for r in files})==len(files) and len({r['sha256'] for r in files})==len(files),'distinct admitted sources')
    require({r['sha256'] for r in files}<=set(admission['expected']),'a source is not an admitted content')
    require({p.name for p in root.iterdir()}=={'manifest.json'}|{r['file'] for r in files},'the source root holds more than the admitted sources')
    for r in files:
        p=root/r['file']
        require(p.is_file() and not p.is_symlink() and p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],'admitted source bytes: '+r['id'])
    return m
def load(root,admission):
    """Pinned source paths by track id after the full admitted check."""
    root=P(root).resolve();m=verify(root,admission)
    return {r['id']:root/r['file'] for r in m['files']},sha(root/'manifest.json')
