"""Offline human task packaging. Never upload audio or candidate text."""
import argparse,collections,hashlib,json,os,pathlib,unicodedata,zipfile
from assisted_reference import require,valid_value
from resolve_scope import MANIFEST,FREEZE,read_pinned,resolve
P=pathlib.Path
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def norm(t):return ''.join(unicodedata.normalize('NFC',t).split())
def script_ratio(t):
    chars=[c for c in t if unicodedata.category(c)[0] in 'LM']
    return round(sum('MYANMAR' in unicodedata.name(c,'') for c in chars)/len(chars),4) if chars else None
def distance(a,b):
    # Bounded candidate-to-candidate normalized edit distance, not CER.
    if max(len(a),len(b))>4000:return None
    if len(a)>len(b):a,b=b,a
    row=list(range(len(a)+1))
    for i,y in enumerate(b,1):
        nxt=[i]
        for j,x in enumerate(a,1):nxt.append(min(row[j]+1,nxt[-1]+1,row[j-1]+(x!=y)))
        row=nxt
    return round(row[-1]/max(len(a),len(b),1),4)
def triage(u):
    cs=u['candidates'];require(len(cs)==2 and {x['provider'] for x in cs}=={'omni','whisper'},'two providers')
    cs=sorted(cs,key=lambda x:x['provider'])
    vals=[valid_value('lyrics',c['value']) for c in cs]
    texts=[norm(v['text']) if v['state']=='TEXT' else '' for v in vals]
    kind='BOTH_NO_TEXT' if not any(texts) else 'ONE_NO_TEXT' if not all(texts) else 'SAME_NORMALIZED_TEXT' if texts[0]==texts[1] else 'TEXT_DISAGREEMENT'
    return dict(kind=kind,normalized_edit_distance=distance(*texts) if all(texts) else None,providers=[dict(provider=c['provider'],state=v['state'],normalized_chars=len(t),myanmar_fraction=script_ratio(t)) for c,v,t in zip(cs,vals,texts)])
def verify_bundle(b,role,scope,rows,scope_pin):
    require(b['format']=='assisted-bundle/1' and b['role']==role and b['manifest_sha256']==MANIFEST and b['scope_sha256']==scope_pin and b['acceptedClaims']==0,'bundle binding')
    require([x['unit'] for x in b['units']]==scope['units'],'exact scope order')
    for u in b['units']:
        m=rows[u['unit']]
        require(u['clip_sha256']==m['clip_sha256'] and u['filename']==m['filename'],'clip binding')
        for c in u['candidates']:valid_value(role,c['value'])
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ('root','scope','lyrics','music','html','out'):p.add_argument('--'+k,type=P,required=True)
    for k in ('scope-pin','lyrics-pin','music-pin','html-pin'):p.add_argument('--'+k,required=True)
    a=p.parse_args()
    root=a.root/'operator/reference-clips-204';fr=a.root/'operator/research-203/reference-freeze'
    m=read_pinned(root/'blind-manifest.private.json',MANIFEST);f=read_pinned(fr/'receipt.private.json',FREEZE)
    mapping=read_pinned(fr/'mapping.private.json',f['file_sha256']['mapping.private.json'])
    scope=read_pinned(a.scope,a.scope_pin);require(scope==resolve(mapping,m,MANIFEST),'exact development cohort')
    rows={u['unit']:u for u in m['units']}
    lyrics=read_pinned(a.lyrics,a.lyrics_pin);music=read_pinned(a.music,a.music_pin)
    verify_bundle(lyrics,'lyrics',scope,rows,a.scope_pin);verify_bundle(music,'music',scope,rows,a.scope_pin)
    require(sha(a.html)==a.html_pin,'HTML pin')
    require(a.out.parent.is_dir() and a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'fresh private output')
    counts=collections.Counter();ts=[]
    for i,u in enumerate(lyrics['units'],1):
        t=triage(u);counts[t['kind']]+=1;ts.append(dict(clip_number=i,unit=u['unit'],**t))
    report=dict(format='lyrics-disagreement-triage/1',lyrics_bundle_sha256=a.lyrics_pin,scope_sha256=a.scope_pin,counts=dict(counts),units=ts,acceptedClaims=0)
    instructions=('Audio-KG offline human task. Candidates are not references.\n'
    'Unzip locally; open workbench.html with Chromium/Edge. Choose one role bundle at a time, enter its exact SHA256 below and select all WAV files from clips/.\n'
    'Lyrics: lyrics-bundle.private.json SHA256 '+a.lyrics_pin+'\n'
    'Music: music-bundle.private.json SHA256 '+a.music_pin+'\n'
    'Use Author mode, listen to each clip, edit and save, export JSON. Review mode uses the same bundle and original author export; separate qualified reviewer listens and confirms/corrects/rejects. Resume uses prior export. The optional lyrics-triage JSON lists disagreement diagnostics by clip number, not correctness. Prioritize missing text and disagreement, but listen to ALL units. Do not mark abstention as no singing. No network needed. Do not redistribute or upload without authorization. Independent 12 clips are excluded. Candidate-only, not knowledge admission.\n')
    with zipfile.ZipFile(a.out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        z.write(a.html,'workbench.html');z.write(a.lyrics,'lyrics-bundle.private.json');z.write(a.music,'music-bundle.private.json')
        z.writestr('lyrics-triage.private.json',canonical(report));z.writestr('README.txt',instructions)
        for u in scope['units']:
            row=rows[u];p=root/'clips'/row['filename']
            require(p.is_file() and not p.is_symlink() and p.stat().st_mode&0o077==0 and sha(p)==row['clip_sha256'],'WAV pin')
            z.write(p,'clips/'+row['filename'])
    with zipfile.ZipFile(a.out) as z:
        require(len(z.namelist())==len(set(z.namelist()))==37 and z.testzip() is None,'archive integrity')
        for n,h in [('workbench.html',a.html_pin),('lyrics-bundle.private.json',a.lyrics_pin),('music-bundle.private.json',a.music_pin)]:
            require(hashlib.sha256(z.read(n)).hexdigest()==h,'archive payload pin')
        for u in scope['units']:
            m=rows[u];require(hashlib.sha256(z.read('clips/'+m['filename'])).hexdigest()==m['clip_sha256'],'archive WAV pin')
    print(canonical(dict(status='PRIVATE_HUMAN_PACKAGE_CANDIDATE_ONLY',clips=32,entries=37,zip_bytes=a.out.stat().st_size,zip_sha256=sha(a.out),lyrics_triage=dict(counts),acceptedClaims=0,external_transfer=False)))
if __name__=='__main__':main()
