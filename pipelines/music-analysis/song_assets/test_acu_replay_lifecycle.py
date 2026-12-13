"""Focused actual tests with original Store and Lifecycle, generated PCM only."""
import hashlib, json, pathlib, resource, sys, tempfile, threading, time
import acu_live_consumer as live
from acu_live_cancel import Lifecycle
from acu_replay_lifecycle import replay_existing


def run():
    start=time.monotonic(); cases=[]
    with tempfile.TemporaryDirectory(prefix="i01p-") as tmp:
        p=pathlib.Path(tmp); p.chmod(0o700); store=live.Store(p)
        pcm=b"\0"*live.PCM_BYTES
        source=hashlib.sha256(pcm).hexdigest()
        receipt=dict(scope="I01P_GENERATED_ONLY",source_sha256=source,output_sha256=source)
        ref=store.put(receipt,pcm)
        assert store.get(ref)==(receipt,pcm)

        def snap():
            return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest()
                    for f in p.rglob("*") if f.is_file()}

        stable=snap(); live_grant={"generation":1,"ref":ref}; grant=dict(live_grant)
        def auth(g,r):return g==live_grant and r==ref
        def call(l,authorize=auth,g=grant):
            return replay_existing(store,receipt,pcm,lifecycle=l,grant=g,authorize=authorize)
        def record(name,l,v,status):
            assert v["status"]==status,(name,v)
            assert l.terminal and l.cancel() is False,name
            assert snap()==stable and len(list(p.iterdir()))==1,name
            assert hashlib.sha256(pcm).hexdigest()==source
            cases.append(dict(name=name,status=status,terminal=l.terminal,late_cancel=False,
                              bundle_unchanged=True,result=v))
        l=Lifecycle();record("verified_replay",l,call(l),"RENDERED")
        l=Lifecycle();assert l.cancel();record("cancel_before_read",l,call(l),"CANCELLED")
        original_get=store.get
        entered=threading.Event();release=threading.Event();out=[]
        def delayed(r):
            entered.set();assert release.wait(3);return original_get(r)
        store.get=delayed;l=Lifecycle()
        worker=threading.Thread(target=lambda:out.append(call(l)));worker.start()
        try:
            assert entered.wait(3);assert l.cancel()
        finally:
            release.set();worker.join(3);store.get=original_get
        assert not worker.is_alive() and len(out)==1
        record("cancel_during_readback",l,out[0],"CANCELLED")
        # Force the successful terminal decision to own the lock while a
        # distinct cancellation thread attempts cancellation.
        l=Lifecycle();entered=threading.Event();release=threading.Event()
        attempting=threading.Event();out=[];cancel_out=[];count=[0]
        def terminal_auth(g,r):
            count[0]+=1
            if count[0]==2:
                entered.set();assert release.wait(3)
            return auth(g,r)
        worker=threading.Thread(target=lambda:out.append(call(l,terminal_auth)))
        def late():
            attempting.set();cancel_out.append(l.cancel())
        canceller=threading.Thread(target=late);worker.start()
        try:
            assert entered.wait(3);canceller.start();assert attempting.wait(3)
        finally:
            release.set();worker.join(3)
            if canceller.ident is not None:canceller.join(3)
        assert not worker.is_alive() and not canceller.is_alive() and cancel_out==[False] and len(out)==1
        record("terminal_wins_concurrent_cancel",l,out[0],"RENDERED")
        l=Lifecycle();record("stale_grant",l,call(l,g={"generation":0,"ref":ref}),"BLOCKED")
        def revoked(r):
            value=original_get(r);live_grant["generation"]=2;return value
        store.get=revoked;l=Lifecycle()
        try:v=call(l)
        finally:store.get=original_get;live_grant["generation"]=1
        record("revoked_during_readback",l,v,"BLOCKED")
        def auth_fail(*_):raise RuntimeError("unresolved")
        l=Lifecycle();record("authority_exception",l,call(l,authorize=auth_fail),"BLOCKED")
        def fail(r):raise OSError("injected readback failure")
        store.get=fail;l=Lifecycle()
        try:v=call(l)
        finally:store.get=original_get
        assert v["reconciliation_required"] and v["possible_committed_ref"]==ref
        record("readback_fault_retains_bundle",l,v,"FAILED")
        l=Lifecycle();record("readback_reconciliation",l,call(l),"RENDERED")
        f=p/ref/"pcm.f32";corrupt=b"\1"+pcm[1:];f.write_bytes(corrupt)
        corrupt_snapshot=snap();l=Lifecycle()
        try:
            v=call(l);assert v["status"]=="FAILED" and v["reconciliation_required"]
            assert snap()==corrupt_snapshot and l.terminal and l.cancel() is False
            cases.append(dict(name="actual_digest_corruption",status="FAILED",terminal=True,
                              late_cancel=False,bundle_unchanged=True,result=v))
        finally:f.write_bytes(pcm)
        assert snap()==stable
        l=Lifecycle();record("retry_after_repair",l,call(l),"RENDERED")
        l=Lifecycle()
        v=replay_existing(store,receipt,b"\1"+pcm[1:],lifecycle=l,grant=grant,authorize=auth)
        record("invalid_expected_digest",l,v,"REJECTED")
        l=Lifecycle();assert call(l)["status"]=="RENDERED"
        try:call(l)
        except ValueError:pass
        else:raise AssertionError("terminal lifecycle reused")
        assert snap()==stable
        cases.append(dict(name="reject_reused_terminal_lifecycle",status="REJECTED",terminal=True,bundle_unchanged=True))
        assert all(not x.name.startswith(".stage-") for x in p.iterdir())
        observed=dict(source_sha256=source,existing_ref=ref,immutable_file_hashes=stable,
                      bundles=1,bytes=sum(f.stat().st_size for f in p.rglob("*") if f.is_file()))
    assert not p.exists()
    print(json.dumps(dict(result="PASS",scope="fixed generated existing-ref replay only",
        cases=cases,case_count=len(cases),observed=observed,temporary_store_removed=True,
        python=sys.version,wall_seconds=time.monotonic()-start,
        rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,gpu=0),sort_keys=True))

if __name__=="__main__":run()
