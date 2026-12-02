"""Payload-level difference statistics of the stages whose payload differs
between the harness's two ledgers of one source. Read-only; prints shapes,
counts and magnitudes, no full vectors.
  usage: python akg-payload-diff.py <original.sqlite> <served.sqlite> <stage name> [...]
"""
import json,sqlite3,sys,math
def ro(p):return sqlite3.connect('file:'+p+'?mode=ro',uri=True)
a,b=ro(sys.argv[1]),ro(sys.argv[2])
def payload(db,name):
    r=db.execute('SELECT payload FROM stage WHERE name=?',(name,)).fetchall();assert len(r)==1;return json.loads(r[0][0])
def walk(x,y,path='',out=None):
    if out is None:out=[]
    if isinstance(x,dict) and isinstance(y,dict):
        for k in sorted(set(x)|set(y)):
            if k not in x or k not in y:out.append((path+'/'+k,'missing',None))
            else:walk(x[k],y[k],path+'/'+k,out)
    elif isinstance(x,list) and isinstance(y,list):
        if len(x)!=len(y):out.append((path,'length',len(x),len(y)))
        for i,(u,v) in enumerate(zip(x,y)):walk(u,v,'%s[%d]'%(path,i),out)
    else:
        if x!=y:out.append((path,'value',x,y))
    return out
for name in sys.argv[3:]:
    pa,pb=payload(a,name),payload(b,name);print('==',name,'top keys',sorted(pa))
    d=walk(pa,pb);print(' differing leaves',len(d))
    num=lambda v:isinstance(v,(int,float)) and not isinstance(v,bool)
    numeric=[t for t in d if len(t)==4 and num(t[2]) and num(t[3])]
    other=[t for t in d if t not in numeric]
    if numeric:
        rel=[abs(t[2]-t[3])/max(abs(t[2]),abs(t[3]),1e-300) for t in numeric];ab=[abs(t[2]-t[3]) for t in numeric]
        print(' numeric leaves differing',len(numeric),'max_abs',max(ab),'max_rel',max(rel),'rel>1e-9:',sum(1 for r in rel if r>1e-9),'rel>1e-6:',sum(1 for r in rel if r>1e-6),'rel>1e-3:',sum(1 for r in rel if r>1e-3))
        for t in numeric[:8]:print('   ',t[0],t[2],t[3])
    for t in other[:10]:print('   other',t[0],t[1],str(t[2])[:200],'|',str(t[3])[:260] if len(t)>3 else '')
    for t in d[:3]:
        if len(t)==4 and isinstance(t[2],list):
            x,y=t[2],t[3];print('   list leaf',t[0],'len',len(x),len(y),'first',x[:4],y[:4])
