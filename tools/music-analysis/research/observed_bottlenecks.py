"""Read-only exact historic snapshot diagnostics and scheduling scenario, no inference."""
import collections,contextlib,hashlib,json,math,pathlib,sqlite3,tempfile,sys
from reference_plan import pin,shadow,require
from verified_triage import capture,verify_original
P=pathlib.Path
GPU={'separation','asr_whisper','asr_omni'}
def scenario(tracks,capacity=2):
    """Two resource lanes, in-order per-track DAG, bounded active tracks.
    Durations are completion-interval proxies, not measured service time."""
    require(type(capacity) is int and 1<=capacity<=10,'capacity')
    tasks=[list(t) for t in tracks];next_i=0;active={};running={};now=0.;finished=0;peak=0
    while finished<len(tasks):
        while next_i<len(tasks) and len(active)<capacity:
            active[next_i]=0;next_i+=1;peak=max(peak,len(active))
        for lane in ('gpu','cpu'):
            if lane in running:continue
            busy={v[0] for v in running.values()}
            for i,j in sorted(active.items()):
                if i in busy:continue
                n,d=tasks[i][j]
                if ('gpu' if n in GPU else 'cpu')!=lane:continue
                require(math.isfinite(d) and d>=0,'duration')
                running[lane]=(i,now+d);break
        require(bool(running),'scheduler stalled')
        now=min(v[1] for v in running.values())
        for lane,(i,end) in list(running.items()):
            if end!=now:continue
            del running[lane];active[i]+=1
            if active[i]==len(tasks[i]):del active[i];finished+=1
    return {'modeled_seconds':round(now,3),'peak_inflight':peak,'tracks':finished}
def main():
    r=P(sys.argv[1]);d=P(sys.argv[2])
    cohorts=[
        ('gpu-a0-184','90471f59d7fec5dd675d67cc481d1f19fbec91cc905d7c0142b7afe33f07ae94','asr.private.json','4747dfcc6557fe6ef2ac9929e64bcdf0cce460d1fce1c3d6880fe93934cd5c20'),
        ('gpu-a1-drive-six-196','7bcc4c8f727a162ee289270839f0d4bcee3514f846fa93ddb2b97a2624671dd5','asr.private.json','f95cfa0e8ebf1b4c6f3b53eacfe273c2e49f12ddfb2e9cfb4e25414f98ef1a55'),
        ('gpu-a1-drive-three-201','408e16d7921379683322280d34c240e61f5787ec5c7c5d41c048f1acd041a9a1','verified-triage/asr.private.json','846b469097e2ef350221899c0fc0ddbc9f8904d985e03ef743c7777c9f6711cd')]
    totals=collections.Counter();gap=collections.Counter();routes=collections.Counter();refs=collections.Counter();seen=set();tracks=[];saved=0.;candidate=0;verified=0;duration=0.
    for name,dh,report,rh in cohorts:
        a=pin(r/name/report,rh);by={x['content_sha']:x for x in a['records']};duration+=sum(x['duration_s'] for x in a['records'])
        p=r/name/'observations.private.sqlite'
        with tempfile.TemporaryDirectory(dir=d) as td:
            snap=P(td)/'snapshot.sqlite';stamp=capture(p,snap,dh)
            with contextlib.closing(sqlite3.connect(snap.as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
                rows=c.execute('select source_id,plan,content_sha from completion').fetchall()
                require(len(rows)==len(by) and {x[2] for x in rows}==set(by) and not seen&set(by),'cohort')
                seen.update(by)
                for s,pl,h in rows:
                    require(pl==a['plan'],'plan')
                    records=c.execute("select stage,updated from attempt where source_id=? and status='DONE' order by updated",(s,)).fetchall()
                    require(len(records)==11 and records[0][0]=='acoustic','timing sequence')
                    work=[(n,max(0,t-records[j-1][1])) for j,(n,t) in enumerate(records) if j]
                    tracks.append(work);totals.update(dict(work))
                    if shadow(by[h])=='OMNI_ONLY_EXPERIMENT_CANDIDATE':
                        candidate+=1;saved+=dict(work)['asr_whisper']
                    payload=json.loads(c.execute("select payload from stage where content_sha=? and name='knowledge_context'",(h,)).fetchone()[0])
                    require(payload['acceptedClaims']==0,'knowledge scope')
                    gap.update(payload['unresolved'])
                    for m in payload['method_plans'].values():
                        require(m['acceptedClaims']==0 and not m['execution_authorized_by_knowledge'],'method authority')
                        refs[(m['stage'],m['reference_needed'])]+=1
                        verified+=int(m['reference_verified']);routes[m['route']]+=1
            verify_original(p,dh,stamp)
    require(len(seen)==len(tracks)==11,'exact 11')
    # keep same source order; evaluate scheduling only on observed non-first intervals.
    seq=scenario(tracks,1);parallel=scenario(tracks,2)
    result={'status':'HISTORICAL_DIAGNOSTIC_AND_SCENARIO_ONLY','tracks':11,'audio_duration_s':duration,'intervals_s':{k:round(v,3) for k,v in sorted(totals.items())},'omni_only_hypothesis':{'tracks':candidate,'whisper_interval_s_hypothetically_avoided':round(saved,3)},'scenario_serial':seq,'scenario_two_inflight':parallel,'unresolved_per_track':dict(gap),'method_routes':dict(routes),'reference_need_counts':[{'stage':k[0],'need':k[1],'count':v} for k,v in sorted(refs.items())],'reference_verified_methods':verified,'acceptedClaims':0,'limitations':['completion timestamp intervals include unknown overhead; first acoustic and inter-track gaps excluded','simulation not actual concurrency or model load benchmark','no skip or new claim authority']}
    f=d/'observed-bottlenecks.json'
    with f.open('x') as w:json.dump(result,w,sort_keys=True)
    print(json.dumps(result,sort_keys=True));print('SHA256',hashlib.sha256(f.read_bytes()).hexdigest())
if __name__=='__main__':main()
