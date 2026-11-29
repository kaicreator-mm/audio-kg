"""Private paired-reference scoring. No lyrics printed. No reference => no CER."""
import argparse,json,unicodedata,pathlib,sqlite3,math,os

def normalize(s):
    if not isinstance(s,str):raise ValueError('text must be Unicode')
    # Fixed explicit policy: NFC and ignore whitespace/punctuation; retain marks, digits, mixed script.
    # Not automatic Zawgyi conversion or a Myanmar syllable tokenizer.
    return ''.join(c for c in unicodedata.normalize('NFC',s) if not c.isspace() and not unicodedata.category(c).startswith('P'))
def edits(a,b):
    if len(a)>20000 or len(b)>20000 or len(a)*len(b)>25_000_000:raise ValueError('edit distance budget')
    row=list(range(len(b)+1))
    for i,c in enumerate(a,1):
        new=[i]
        for j,d in enumerate(b,1):new.append(min(row[j]+1,new[-1]+1,row[j-1]+(c!=d)))
        row=new
    return row[-1]
def score(ref,pred):
    a,b=normalize(ref),normalize(pred);n=len(a)
    if n==0:return {'reference_chars':0,'edits':None,'cer':None,'nonempty_prediction':bool(b)}
    e=edits(a,b);return {'reference_chars':n,'edits':e,'cer':e/n,'nonempty_prediction':bool(b)}
def evaluate(db,refs,stage_ids):
    if not isinstance(refs,list) or not refs:raise ValueError('nonempty reference list required')
    by={}
    for ref in refs:
        h=ref['content_sha'];s=ref['reference_text']
        if not isinstance(h,str) or len(h)!=64 or h in by or ref.get('verification')!='HUMAN_VERIFIED':raise ValueError('duplicate/unverified reference')
        by[h]=s
    out={};paired=set(by)
    for name,by_hash in stage_ids.items():
        if name not in ('asr_omni','asr_whisper') or not isinstance(by_hash,dict):raise ValueError('bad ASR stage selection')
        rows={}
        for h,key in by_hash.items():
            if h not in by:continue
            row=db.execute('SELECT payload FROM stage WHERE content_sha=? AND name=? AND identity=?',(h,name,key)).fetchone()
            if row:rows[h]=row[0]
        paired.intersection_update(rows);out[name]=rows
    if not paired:return {'status':'NO_PAIRED_REFERENCE','paired_tracks':0,'reference_tracks':len(by),'scores':{}}
    result={}
    for name,rows in out.items():
        vals=[score(by[h],''.join(s['text'] for s in json.loads(rows[h])['segments'])) for h in sorted(paired)];n=sum(v['reference_chars'] for v in vals);e=sum(v['edits'] or 0 for v in vals)
        result[name]={'reference_chars':n,'edits':e,'micro_cer':e/n if n else None,'empty_reference_tracks':sum(v['reference_chars']==0 for v in vals),'nonempty_on_empty_tracks':sum(v['reference_chars']==0 and v['nonempty_prediction'] for v in vals)}
    return {'status':'PAIRED_PRIVATE_EVALUATION','paired_tracks':len(paired),'reference_tracks':len(by),'missing_paired_tracks':len(by)-len(paired),'scores':result,'normalization':'NFC_strip_whitespace_punctuation_v1','limitations':['CER is codepoint-based, not syllable accuracy','references must be independently verified and group-isolated; status string does not prove that','no timing evaluation without independently annotated alignment']}
if __name__=='__main__':
    os.umask(0o077);a=argparse.ArgumentParser();a.add_argument('--db',required=True);a.add_argument('--references',required=True);a.add_argument('--stage-ids',required=True);a.add_argument('--out',required=True);x=a.parse_args();ids=json.loads(pathlib.Path(x.stage_ids).read_text());refs=json.loads(pathlib.Path(x.references).read_text())
    if not ids:raise ValueError('no selected stage identity')
    with sqlite3.connect(pathlib.Path(x.db).resolve().as_uri()+'?mode=ro',uri=True) as db:r=evaluate(db,refs,ids)
    pathlib.Path(x.out).write_text(json.dumps(r,ensure_ascii=False,allow_nan=False))
