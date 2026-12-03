"""Candidate-only local CPU chord comparison; no external model or reference."""
import argparse, hashlib, json, os, pathlib, time
from assisted_reference import prepare, valid_value, require
from resolve_scope import MANIFEST, FREEZE, read_pinned, resolve
P=pathlib.Path
METHODS=('stft_mix_fixed','cqt_mix_fixed','cqt_mix_beat_estimated')
def convert(seq):
    require(bool(seq),'empty prediction')
    out=[];pos=0
    for i,(a,b,l) in enumerate(seq):
        end=20000 if i==len(seq)-1 else round(b*1000)
        require(abs(round(a*1000)-pos)<=1 and pos<=end<=20000,'prediction grid')
        if end==pos:continue
        row={'start_ms':pos,'end_ms':end,'state':'TRIAD' if l is not None else 'AMBIGUOUS','label':l}
        if out and out[-1]['state']==row['state'] and out[-1]['label']==l:out[-1]['end_ms']=end
        else:out.append(row)
        pos=end
    return valid_value('music',{'intervals':out})
def write(p,x):
    with p.open('x',encoding='utf8') as f:json.dump(x,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--scope',type=P,required=True);a.add_argument('--scope-pin',required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args()
    require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','CPU-only environment required')
    import numpy as np, librosa, importlib.metadata as md
    from harmony_benchmark import estimate, SR
    b=x.root/'operator/reference-clips-204'; f=x.root/'operator/research-203/reference-freeze'
    m=read_pinned(b/'blind-manifest.private.json',MANIFEST);frozen=read_pinned(f/'receipt.private.json',FREEZE)
    mapping=read_pinned(f/'mapping.private.json',frozen['file_sha256']['mapping.private.json'])
    scope=read_pinned(x.scope,x.scope_pin)
    require(scope==resolve(mapping,m,MANIFEST),'scope mismatch')
    require(x.out.is_dir() and x.out.stat().st_mode&0o077==0 and not list(x.out.iterdir()),'empty private output')
    rows={u['unit']:u for u in m['units']}; results={k:[] for k in METHODS};start=time.monotonic()
    for i,u in enumerate(scope['units']):
        row=rows[u];p=b/'clips'/row['filename'];require(p.is_file() and not p.is_symlink() and p.stat().st_mode&0o077==0,'clip permissions')
        require(hashlib.sha256(p.read_bytes()).hexdigest()==row['clip_sha256'],'clip bytes')
        y,sr=librosa.load(p,sr=SR,mono=True);require(sr==SR and len(y)==SR*20 and np.isfinite(y).all(),'decoded audio')
        for method in METHODS:
            results[method].append({'unit':u,'clip_sha256':row['clip_sha256'],'value':convert(estimate(y,method,[]))})
        print(json.dumps({'completed_clips':i+1,'total':32}),flush=True)
    paths=[]
    for method in METHODS:
        p=x.out/(method+'.private.json')
        write(p,dict(format='independent-candidate/1',role='music',manifest_sha256=MANIFEST,provider='algorithm:'+method,model='librosa:'+md.version('librosa')+'/shared-triad-templates',run_id=x.scope_pin[:16],units=results[method]));paths.append(p)
    bundle=prepare(b/'blind-manifest.private.json',MANIFEST,x.scope,'music',paths);p=x.out/'music-bundle.private.json';write(p,bundle)
    from collections import Counter
    print(json.dumps({'status':'MUSIC_CANDIDATES_ONLY_NOT_REFERENCE','clips':32,'method_outputs':96,'methods':list(METHODS),'agreement':dict(Counter(z['agreement'] for z in bundle['units'])),'bundle_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'elapsed_s':round(time.monotonic()-start,2),'acceptedClaims':0},sort_keys=True))
if __name__=='__main__':main()
