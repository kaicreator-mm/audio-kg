"""Row-level difference of two ledgers of one source (the harness's nine tables), read-only.
  usage: python akg-ledger-diff.py <original.sqlite> <served.sqlite>
"""
import json,sqlite3,sys
def ro(p):return sqlite3.connect('file:'+p+'?mode=ro',uri=True)
a,b=ro(sys.argv[1]),ro(sys.argv[2])
for db,n in ((a,'original'),(b,'served')):print(n,'integrity',db.execute('PRAGMA integrity_check').fetchone()[0])
S=lambda db:{(c,n):(i,p) for c,n,i,p in db.execute('SELECT content_sha,name,identity,payload FROM stage')}
B=lambda db:{(c,n):(x,h) for c,n,x,h in db.execute('SELECT content_sha,name,inputs,payload_sha256 FROM stage_binding')}
O=lambda db:{(c,n):(s,r) for c,n,s,r in db.execute('SELECT content_sha,name,source_id,receipt_sha256 FROM stage_origin')}
SA,SB,Ba,Bb,Oa,Ob=S(a),S(b),B(a),B(b),O(a),O(b)
def keydiff(x,y):
    try:px,py=json.loads(x),json.loads(y)
    except ValueError:return ['<not json>']
    if not isinstance(px,dict) or not isinstance(py,dict):return ['<not an object>'] if px!=py else []
    return sorted({k for k in set(px)|set(py) if px.get(k)!=py.get(k)})
for k in sorted(SA,key=lambda k:k[1]):
    n=k[1];ia,pa=SA[k];ib,pb=SB.get(k,(None,None));xa,ha=Ba.get(k,(None,None));xb,hb=Bb.get(k,(None,None));oa=Oa.get(k);ob=Ob.get(k,(None,None))
    print('%-20s identity %s | payload %s (keys differing: %s) | payload_sha256 %s | inputs %s (keys differing: %s) | origin %s'%(n,'equal' if ia==ib else 'DIFFERENT','equal' if pa==pb else 'DIFFERENT',(keydiff(pa,pb) if pa!=pb else []),'equal' if ha==hb else 'DIFFERENT','equal' if xa==xb else 'DIFFERENT',(keydiff(xa,xb) if xa!=xb else []),'equal' if oa==ob else 'DIFFERENT %s %s'%(oa,ob)))
    if ia!=ib:print('    identity original',ia,'\n    identity served  ',ib)
    if xa!=xb and keydiff(xa,xb):
        try:px,py=json.loads(xa),json.loads(xb)
        except ValueError:px=py=None
        if isinstance(px,dict) and isinstance(py,dict):
            for kk in keydiff(xa,xb):print('    inputs[%s] original %s\n    inputs[%s] served   %s'%(kk,json.dumps(px.get(kk),sort_keys=True)[:300],kk,json.dumps(py.get(kk),sort_keys=True)[:300]))
