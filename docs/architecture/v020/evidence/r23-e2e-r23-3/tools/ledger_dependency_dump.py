"""Read-only: compare each phase receipt's recorded inputs with the outputs
recorded by earlier phases, per track, in one arm ledger. Prints exact
mismatching keys and shapes. Opens the database read-only; writes nothing."""
import json,sqlite3,sys,pathlib
root=pathlib.Path(sys.argv[1])
con=sqlite3.connect((root/'orchestration.sqlite').as_uri()+'?mode=ro',uri=True)
rows=con.execute('SELECT ordinal,name,receipt FROM phase ORDER BY ordinal').fetchall()
print('phases',[(r[0],r[1]) for r in rows])
roles={}
for ordinal,name,receipt in rows:
    r=json.loads(receipt)
    print('== ordinal',ordinal,name,'receipt keys',sorted(r.keys()))
    for sid,inp in sorted(r['inputs'].items()):
        if ordinal==0:roles[sid]={}
        for k,v in inp.items():
            have=roles[sid].get(k,'<absent>')
            if have!=v:
                print('  MISMATCH sid=%s key=%s'%(sid,k))
                print('     input :',json.dumps(v,sort_keys=True)[:400])
                print('     output:',json.dumps(have,sort_keys=True)[:400])
            else:
                print('  ok sid=%s key=%s'%(sid,k))
    for sid,out in r['outputs'].items():
        roles.setdefault(sid,{}).update(out)
    print('  outputs:',{sid:sorted(out.keys()) for sid,out in r['outputs'].items()})
print('tables',[t[0] for t in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()])
for t in ('phase','completion','attempt','stage','stage_binding','stage_origin','source','source_origin'):
    try:print(' ',t,con.execute('SELECT count(*) FROM %s'%t).fetchone()[0])
    except Exception as e:print(' ',t,'-',e)
