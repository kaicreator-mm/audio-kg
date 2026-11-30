"""Create private reference-review tasks from exact sealed observation snapshots."""
import collections,contextlib,hashlib,json,pathlib,sqlite3,sys,tempfile
from paired_contracts import candidate_task,check
from verified_triage import capture,verify_original
P=pathlib.Path
PROFILE='f23139e8420984b7ac834d481376a3b7369f15a86108c23a001f56a13f3aaab4'
COHORTS=(
 ('gpu-a0-184','90471f59d7fec5dd675d67cc481d1f19fbec91cc905d7c0142b7afe33f07ae94','ab497f729f8aa930054f74e1ec5e99d72f31247bac0e21dcc17d3550565097fc','expected.private.json','a5655225d42429b7442239ce8d73fb6d8ce3e94cd59d52f4527f38c5b9003eb8',2),
 ('gpu-a1-drive-six-196','7bcc4c8f727a162ee289270839f0d4bcee3514f846fa93ddb2b97a2624671dd5','50af7f08a23682281e85517174072fc680611bd864edff433250225b69f5fc55','a1-owner-pilot-intake/expected.private.json','eb8e55e521093290391ffd73da42badac3278364e69565ba8cb16455e3275dcb',6),
 ('gpu-a1-drive-three-201','408e16d7921379683322280d34c240e61f5787ec5c7c5d41c048f1acd041a9a1','50af7f08a23682281e85517174072fc680611bd864edff433250225b69f5fc55','a1-three-intake-201/expected.private.json','5b390cf482d4594151037a81fe47adcae77044f55d06cbd76cf1f10cca272978',3))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(root,out):
    check(not out.exists() and out.parent.stat().st_mode&0o077==0,'fresh private output')
    check(sha(root/'profile.private.json')==PROFILE,'profile drift')
    tasks=[];seen=set()
    for name,dh,plan,ex,eh,n in COHORTS:
        check(sha(root/ex)==eh,'expected drift');expected=json.loads((root/ex).read_text())
        p=root/name/'observations.private.sqlite'
        with tempfile.TemporaryDirectory(dir=out.parent) as td:
            snap=P(td)/'snapshot.sqlite';stamp=capture(p,snap,dh)
            with contextlib.closing(sqlite3.connect(snap.as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
                check(c.execute('pragma integrity_check').fetchall()==[('ok',)] and c.execute('pragma foreign_key_check').fetchall()==[],'integrity')
                rows=c.execute('select source_id,plan,content_sha from completion').fetchall()
                check(len(rows)==len(expected)==n and {s:h for s,pl,h in rows}==expected and all(pl==plan for s,pl,h in rows) and not seen&set(expected.values()),'scope')
                seen.update(expected.values())
                for s,pl,h in rows:
                    binding=c.execute('select context_identity from completion_binding where source_id=? and plan=?',(s,pl)).fetchone()
                    stages={name:(i,raw) for name,i,raw in c.execute('select name,identity,payload from stage where content_sha=?',(h,))}
                    check(len(stages)==11 and binding and stages['knowledge_context'][0]==binding[0],'context identity')
                    ctx=json.loads(stages['knowledge_context'][1])
                    check(ctx['acceptedClaims']==0 and set(ctx['method_plans'])==set(stages)-{'knowledge_context'},'context scope')
                    for stage,m in sorted(ctx['method_plans'].items()):
                        check(m['stage']==stage,'stage route')
                        i,raw=stages[stage]
                        # Hash exact stored UTF-8 payload bytes, not reserialized JSON.
                        b={'content_sha':h,'plan':pl,'context_identity':binding[0],'stage_identity':i,'payload_sha256':hashlib.sha256(raw.encode()).hexdigest(),'profile_sha256':PROFILE}
                        q=candidate_task(b,m)
                        q['payload_hash_kind']='SQLITE_STORED_UTF8'
                        q['snapshot_sha256']=dh
                        q['missing_observations']=m['missing_observations']
                        tasks.append(q)
            verify_original(p,dh,stamp)
    check(len(seen)==11 and len(tasks)==110 and len({(t['content_sha'],t['stage']) for t in tasks})==110,'exact queue')
    result={'status':'REFERENCE_REVIEW_QUEUE_ONLY','acceptedClaims':0,'tasks':tasks}
    with out.open('x') as f:json.dump(result,f,ensure_ascii=False,sort_keys=True)
    print(json.dumps({'tracks':11,'tasks':len(tasks),'routes':dict(collections.Counter(t['candidate_route'] for t in tasks)),'reference_types':dict(collections.Counter(t['reference_requirement'] for t in tasks)),'sha256':sha(out),'acceptedClaims':0},sort_keys=True))
if __name__=='__main__':run(P(sys.argv[1]),P(sys.argv[2]))
