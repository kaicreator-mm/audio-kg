"""Collect assisted author/reviewer returns into a private, non-admitted queue.

A completed declaration is not proof of listening or qualification. Never
convert assisted references into independent blind truth or directly call
evidence_chain.verify(). No predictions for held-out units are read.
"""
import argparse,collections,hashlib,json,os,pathlib
from assisted_reference import require,validate,ishash
from resolve_scope import MANIFEST,FREEZE,read_pinned,resolve
from build_human_package import verify_bundle,sha
P=pathlib.Path
def reconcile(bundle,bpin,author=None,apin=None,review=None,rpin=None):
    require(bundle['role'] in ('lyrics','music') and bundle['acceptedClaims']==0,'candidate only')
    if author is not None:
        require(ishash(apin) and author['mode']=='author','author pin/mode')
        validate(bundle,bpin,author)
    if review is not None:
        require(author is not None and ishash(rpin) and review['mode']=='review','review pin/mode')
        validate(bundle,bpin,review,author,apin)
    aa={x['unit']:x for x in author['units']} if author else {}
    rr={x['unit']:x for x in review['units']} if review else {}
    queue=[]
    for u in bundle['units']:
        key=u['unit'];a=aa.get(key);r=rr.get(key)
        reasons=[]
        if not a:status='WAIT_AUTHOR'
        elif not r:status='WAIT_REVIEW'
        else:
            v=r['value'];states=[v['state']] if bundle['role']=='lyrics' else [x['state'] for x in v['intervals']]
            if r['decision']=='REJECT':reasons.append('REJECTED')
            if r['decision']=='CORRECT':reasons.append('CORRECTION_REQUIRES_CONFIRMATION')
            if a['uncertain'] or r['uncertain']:reasons.append('UNCERTAIN')
            if any(s=='UNANNOTATED' for s in states):reasons.append('UNANNOTATED')
            if any(s in ('UNINTELLIGIBLE','MIXED_LANGUAGE','AMBIGUOUS','NOT_APPLICABLE','OUTSIDE_VOCAB') for s in states):reasons.append('APPLICABILITY_REVIEW')
            status='ADJUDICATION_REQUIRED' if reasons else 'READY_FOR_AUTHENTICATED_VERIFIED_REVIEW'
        queue.append(dict(unit=key,clip_sha256=u['clip_sha256'],status=status,reasons=reasons,author_value=a['value'] if a else None,review_value=r['value'] if r else None,review_decision=r['decision'] if r else None,reference_tier='ASSISTED_VERIFIED_CANDIDATE',independent_of_predictions=False,reference_verified=False,authority='NOT_ADMITTED',acceptedClaims=0))
    return dict(format='assisted-return-queue/1',role=bundle['role'],bundle_sha256=bpin,author_sha256=apin,review_sha256=rpin,counts=dict(collections.Counter(q['status'] for q in queue)),units=queue,reference_verified=False,acceptedClaims=0)
def resolve_context(root,scope_path,scope_pin):
    b=root/'operator/reference-clips-204';f=root/'operator/research-203/reference-freeze'
    receipt=read_pinned(f/'receipt.private.json',FREEZE)
    mpin=receipt['file_sha256']['mapping.private.json']
    mapping=read_pinned(f/'mapping.private.json',mpin)
    manifest=read_pinned(b/'blind-manifest.private.json',MANIFEST)
    scope=read_pinned(scope_path,scope_pin);require(scope==resolve(mapping,manifest,MANIFEST),'exact development cohort')
    rows={u['unit']:u for u in manifest['units']};byid={u['unit']:u for u in mapping}
    bindings={}
    for u in scope['units']:
        m=rows[u];x=byid[u];p=b/'clips'/m['filename']
        require(m['filename']==u+'.wav' and ishash(x['content_sha']) and ishash(m['clip_sha256']),'scope fields')
        require(p.is_file() and not p.is_symlink() and p.stat().st_mode&0o077==0 and sha(p)==m['clip_sha256'],'actual WAV pin')
        bindings[u]=dict(kind='BLIND_CLIP_INTERVAL',unit=u,content_sha=x['content_sha'],clip_sha256=m['clip_sha256'],manifest_sha256=MANIFEST,mapping_sha256=mpin,interval_ms=[x['start_ms'],x['end_ms']])
    return scope,rows,bindings
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for name in ('root','scope','lyrics','music','out'):p.add_argument('--'+name,type=P,required=True)
    for name in ('scope-pin','lyrics-pin','music-pin'):p.add_argument('--'+name,required=True)
    for role in ('lyrics','music'):
        for kind in ('author','review'):
            p.add_argument('--'+role+'-'+kind,type=P)
            p.add_argument('--'+role+'-'+kind+'-pin')
    a=p.parse_args();scope,rows,bindings=resolve_context(a.root,a.scope,a.scope_pin)
    require(a.out.parent.is_dir() and a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'fresh private output')
    queues=[]
    for role in ('lyrics','music'):
        bpin=getattr(a,role+'_pin');bundle=read_pinned(getattr(a,role),bpin)
        verify_bundle(bundle,role,scope,rows,a.scope_pin)
        args=[]
        for kind in ('author','review'):
            f=getattr(a,role+'_'+kind);pin=getattr(a,role+'_'+kind+'_pin')
            require((f is None)==(pin is None),'return path and pin pair')
            args.extend([read_pinned(f,pin) if f else None,pin])
        q=reconcile(bundle,bpin,*args)
        for u in q['units']:u['scope']=bindings[u['unit']]
        queues.append(q)
    result=dict(format='assisted-reference-intake/1',scope_sha256=a.scope_pin,queues=queues,reference_verified=False,acceptedClaims=0)
    with a.out.open('x',encoding='utf8') as f:json.dump(result,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    print(json.dumps(dict(status='PRIVATE_STRUCTURAL_QUEUE_ONLY',scope_bindings=len(bindings),blind_audio_read=0,roles={q['role']:q['counts'] for q in queues},output_sha256=sha(a.out),reference_verified=False,acceptedClaims=0),sort_keys=True))
if __name__=='__main__':main()
