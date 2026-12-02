"""Derive the second form of the operator readback of an admitted real-song
paired run from its first form (akg-real-readback.py). The first form stopped
at its historical comparison: it read Producer stage rows out of the arms'
orchestration ledgers, which hold phase receipts and completions, not stage
rows (`no such table: stage`). The second form compares what the two kinds of
ledger have in common: the ten observation payloads of each track (the arms'
finalize output) with the historical original-path stage payloads of the same
admitted contents. Everything before the historical section is unchanged.
Every anchor must occur exactly once.
  usage: python patch-real-readback2.py <first form> <second form>
"""
import hashlib,pathlib,sys
src,dst=sys.argv[1:3]
lines=pathlib.Path(src).read_text(encoding='utf-8').split('\n')
def one(pred,what):
    idx=[i for i,l in enumerate(lines) if pred(l)]
    assert len(idx)==1,(what,len(idx))
    return idx[0]
a=one(lambda l:l.startswith('# the historical consistency observation (#226 condition 7 amendment)'),'start of the historical section')
b=one(lambda l:l.startswith("out['historical']="),'end of the historical section')
assert b>a,'order'
c=one(lambda l:l.lstrip().startswith("'per_stage':{arm:hist['arms'][arm]['stages']"),'continuation line of the historical assignment')
assert c==b+1,('the assignment spans two lines',b,c)
NEW='''# the historical consistency observation (#226 condition 7 amendment), second form. The first form of this script
# (akg-real-readback.py) read Producer stage rows out of the arms' orchestration ledgers and stopped on
# `no such table: stage`: an orchestration ledger holds phase receipts and completions. What the two kinds of ledger
# have in common is the observation payload: the arms carry the ten observation payloads of each track in the finalize
# output (validated_observations); the historical original-path database of #202 carries them as stage rows. Compared
# per admitted content and observation name: semantic payload equality (canonical JSON both sides) and the historical
# payload hash against the arm's digest of the same payload. A consistency observation only, never a quality claim.
# For unequal payloads the record names the top-level keys affected and, for numeric leaves, the largest absolute
# difference; no value and no deeper key path is written.
sealed={t['id']:t['sha256'] for t in plan['tracks']}
def ro(p):return sqlite3.connect('file:'+str(P(p).resolve())+'?mode=ro&immutable=1',uri=True)
def stages(db):return {(c,n):(i,p) for c,n,i,p in db.execute('SELECT content_sha,name,identity,payload FROM stage')}
def bindings(db):return {(c,n):b for c,n,b in db.execute('SELECT content_sha,name,payload_sha256 FROM stage_binding')}
def leafdiff(a,b,path='',acc=None):
    """Where two payloads differ: (path, number) for a differing numeric leaf, (path, None) otherwise. Never a value."""
    acc=[] if acc is None else acc
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted(set(a)|set(b),key=str):
            if k not in a or k not in b:acc.append((path+'/'+str(k),None))
            else:leafdiff(a[k],b[k],path+'/'+str(k),acc)
    elif isinstance(a,list) and isinstance(b,list):
        if len(a)!=len(b):acc.append((path,None))
        for i,(x,y) in enumerate(zip(a,b)):leafdiff(x,y,'%s[%d]'%(path,i),acc)
    elif type(a) in (int,float) and type(b) in (int,float):
        if a!=b:acc.append((path,abs(a-b)))
    elif a!=b:acc.append((path,None))
    return acc
h=ro(HIST);H=stages(h);HB=bindings(h)
hist={'integrity':h.execute('PRAGMA integrity_check').fetchone()[0],'stage_rows':len(H),'sources':h.execute('SELECT count(*) FROM source').fetchone()[0],'completions':h.execute('SELECT count(*) FROM completion').fetchone()[0],'historical_stage_names':sorted({k[1] for k in H}),'arms':{}}
for arm in ('stage-major','original-isolated'):
    root=P(out['arms'][arm]['ledger']).parent;roles=roles_from_ledger(root);per={};notes={}
    for sid in sorted(roles):
        v=read_json(root/roles[sid]['validated_observations']['path'])
        for name in sorted(v['observations']):
            k=(sealed[sid],name);p=per.setdefault(name,{'historical':0,'arm':0,'compared':0,'payload_equal':0,'payload_sha256_equal':0})
            p['arm']+=1
            if k not in H:continue
            p['historical']+=1;p['compared']+=1
            try:hp=json.loads(H[k][1])
            except ValueError:notes.setdefault(name,[]).append({'track':sid,'note':'the historical payload is not JSON'});continue
            eq=canonical(v['observations'][name])==canonical(hp)
            p['payload_equal']+=eq;p['payload_sha256_equal']+=(HB.get(k)==digest(v['observations'][name]))
            if not eq:
                d=leafdiff(v['observations'][name],hp);nums=[x[1] for x in d if x[1] is not None]
                notes.setdefault(name,[]).append({'track':sid,'differing_leaves':len(d),'top_level_keys_affected':sorted({x[0].split('/')[1].split('[')[0] for x in d if x[0].count('/')>=1}),'largest_absolute_difference':max(nums) if nums else None})
    hist['arms'][arm]={'observations':per,'unequal':notes}
h.close()
tot=lambda a:{k:sum(v[k] for v in a['observations'].values()) for k in ('compared','payload_equal','payload_sha256_equal')}
out['historical']={'form':2,'stage_rows':hist['stage_rows'],'sources':hist['sources'],'completions':hist['completions'],'integrity':hist['integrity'],'historical_stage_names':hist['historical_stage_names'],
                   'per_observation':{arm:hist['arms'][arm]['observations'] for arm in hist['arms']},'unequal':{arm:hist['arms'][arm]['unequal'] for arm in hist['arms']},'totals':{arm:tot(hist['arms'][arm]) for arm in hist['arms']},
                   'not_comparable':[n for n in hist['historical_stage_names'] if n not in OBS]}'''.split('\n')
lines[a:c+1]=NEW
s='\n'.join(lines)
old="'format':'stage-major-admitted-operator-readback/1'"
assert s.count(old)==1
s=s.replace(old,"'format':'stage-major-admitted-operator-readback/2'")
old2='  argv: <research dir> <label> <code head> <code tree> <plan sha> <config sha> <contract dir name> <historical sqlite>\n'
assert s.count(old2)==1
s=s.replace(old2,old2+'Second form (2026-12-02): the historical comparison compares the ten observation payloads of\nthe finalize output with the historical stage payloads of the same contents; the first\nform stopped on `no such table: stage` (its log is kept with the batch).\n')
pathlib.Path(dst).write_text(s,encoding='utf-8',newline='\n')
print('written',dst,len(s),'bytes',hashlib.sha256(s.encode()).hexdigest())
