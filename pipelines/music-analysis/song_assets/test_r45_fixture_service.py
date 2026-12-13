"""Actual real-pipe stdio transport + fixed generated render/replay witnesses."""
import hashlib,json,os,pathlib,resource,select,tempfile,threading,time
import acu_live_consumer as live
from acu_live_cancel import serve
from r45_fixture_service import FixtureService


class PipeClient:
    def __init__(self,service):
        ir,iw=os.pipe();orr,ow=os.pipe()
        self._in=os.fdopen(iw,"wb",buffering=0)
        self._out=orr;self._buf=b"";self.errors=[]
        def run():
            try:
                with os.fdopen(ir,"rb") as i,os.fdopen(ow,"w",encoding="utf-8") as o:
                    serve(service,stdin=i,stdout=o)
            except BaseException as e:self.errors.append(repr(e))
        self.worker=threading.Thread(target=run,daemon=True);self.worker.start()
    def send(self,m):
        self._in.write((live.old.dumps(m)+"\n").encode())
    def request(self,rid,method="tools/call",args=None):
        p={"_meta":{live.META+"protocolVersion":live.PROTOCOL,
                    live.META+"clientCapabilities":{}}}
        if method=="tools/call":p.update(name="execute",arguments=args)
        self.send(dict(jsonrpc="2.0",id=rid,method=method,params=p))
    def cancel(self,rid):
        self.send(dict(jsonrpc="2.0",method="notifications/cancelled",params={"requestId":rid}))
    def read(self,rid):
        deadline=time.monotonic()+8
        while b"\n" not in self._buf:
            remaining=deadline-time.monotonic()
            assert remaining>0 and select.select([self._out],[],[],remaining)[0],"transport timeout"
            b=os.read(self._out,65536);assert b,"transport closed"
            self._buf+=b
        line,self._buf=self._buf.split(b"\n",1);m=json.loads(line)
        assert m["id"]==rid and "error" not in m,m
        return m["result"]
    def tool(self,rid,args):
        self.request(rid,args=args)
        return self.read(rid)["structuredContent"]["result"]
    def close(self):
        self._in.close();self.worker.join(8);os.close(self._out)
        assert not self.worker.is_alive() and not self.errors,self.errors


def run():
    start=time.monotonic();cases=[];observed={}
    def check(name,ok):
        assert ok,name;cases.append(name)
    with tempfile.TemporaryDirectory(prefix="i01e-") as tmp:
        p=pathlib.Path(tmp);p.chmod(0o700)
        service=FixtureService(p);client=PipeClient(service)
        try:
            args=service.request()
            r=client.tool("first",args)
            check("actual_transport_render_commit",r["state"]=="RENDERED" and not r["replayed"] and service.render_count==1 and service.put_count==1)
            ref=r["output_ref"];receipt,pcm=service.store.get(ref)
            check("actual_pcm_changed_fixed_geometry",len(pcm)==live.PCM_BYTES and receipt["output_sha256"]==hashlib.sha256(pcm).hexdigest()!=receipt["source_sha256"])
            def snapshot():
                return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest()
                        for f in p.rglob("*") if f.is_file()}
            stable=snapshot()
            r=client.tool("replay",args)
            check("actual_transport_existing_ref_no_render_or_put",r["state"]=="RENDERED" and r["replayed"] and r["output_ref"]==ref and service.render_count==service.put_count==1 and snapshot()==stable)
            client.cancel("replay");client.request("after-late","ping");client.read("after-late")
            check("late_cancellation_keeps_commit",snapshot()==stable)
            # Real concurrent transport cancellation during replay readback.
            original=service.store.get;entered=threading.Event();release=threading.Event()
            def delayed(r):
                entered.set();assert release.wait(5);return original(r)
            service.store.get=delayed
            client.request("cancel-replay",args=args)
            assert entered.wait(5)
            try:
                client.cancel("cancel-replay");client.request("cancel-barrier","ping");client.read("cancel-barrier")
            finally:release.set()
            # Acquire the serialized request lock after service returns;
            # terminal is decided by replay helper before lock release.
            with service._lock:service.store.get=original
            client.request("after-cancel","ping");client.read("after-cancel")
            r=client.tool("replay-after-cancel",args)
            check("cancelled_success_suppressed_actual_pipe",r["state"]=="RENDERED" and r["output_ref"]==ref and service.render_count==service.put_count==1 and snapshot()==stable)
            service.set_authority(2,False)
            r=client.tool("revoked",args)
            check("revoked_grant_no_reference",r["state"]=="BLOCKED" and "output_ref" not in r)
            service.set_authority(3,True)
            r=client.tool("stale",args)
            check("stale_generation_rejected",r["state"]=="BLOCKED")
            new=service.request();r=client.tool("new-grant",new)
            check("new_generation_same_bundle",r["state"]=="RENDERED" and r["output_ref"]==ref and r["replayed"])
            # Actual corruption on disk; not repaired by helper.
            f=p/ref/"pcm.f32";corrupt=b"\xff"+pcm[1:]
            assert corrupt!=pcm;f.write_bytes(corrupt);bad=snapshot()
            r=client.tool("corrupt",new)
            check("actual_corrupt_readback_retained",r["state"]=="FAILED" and r["reconciliation_required"] and r["possible_committed_ref"]==ref and snapshot()==bad)
            f.write_bytes(pcm)
            r=client.tool("recovered",new)
            check("reconcile_exact_original_no_duplicate",r["state"]=="RENDERED" and r["output_ref"]==ref and snapshot()==stable and service.render_count==service.put_count==1)
            forged=service.request();forged["request"]["binding"]["frames"]=96000
            r=client.tool("geometry",forged)
            check("wrong_geometry_refused",r["state"]=="BLOCKED")
            forged=service.request();forged["request"]["binding"]["target_clock"]="wrong"
            r=client.tool("clock",forged)
            check("wrong_clock_refused",r["state"]=="BLOCKED")
            forged=service.request();forged["request"]["binding"]["runtime"]["numpy"]="wrong"
            r=client.tool("runtime",forged)
            check("wrong_runtime_refused",r["state"]=="BLOCKED")
            forged=service.request();forged["request"]["binding"]["strength"]=True
            r=client.tool("type-alias",forged)
            check("bool_integer_alias_refused",r["state"]=="BLOCKED")
            forged=service.request();forged["request"]["binding"]["frames"]=192000.0
            r=client.tool("float-alias",forged)
            check("float_integer_alias_refused",r["state"]=="BLOCKED")
            entered=threading.Event();release=threading.Event()
            attempting=threading.Event();changed=threading.Event()
            def delayed_again(ref):
                entered.set();assert release.wait(5);return original(ref)
            def revoke():
                attempting.set();service.set_authority(4,False);changed.set()
            service.store.get=delayed_again
            client.request("serialized-active",args=new)
            assert entered.wait(5)
            w=threading.Thread(target=revoke);w.start()
            try:
                assert attempting.wait(5)
                check("authority_change_waits_for_active_request",not changed.is_set())
            finally:release.set()
            r=client.read("serialized-active")["structuredContent"]["result"]
            w.join(5);assert not w.is_alive() and changed.is_set()
            with service._lock:service.store.get=original
            check("active_request_precedes_revocation",r["state"]=="RENDERED" and r["output_ref"]==ref)
            r=client.tool("after-serialized-revoke",new)
            check("effective_revocation_blocks_next",r["state"]=="BLOCKED" and "output_ref" not in r)
            check("single_immutable_bundle",len(list(p.iterdir()))==1 and snapshot()==stable)
            try:FixtureService(p)
            except ValueError:restart_refused=True
            else:restart_refused=False
            check("nonempty_restart_refused",restart_refused)
            observed=dict(ref=ref,source_sha256=receipt["source_sha256"],
                          output_sha256=receipt["output_sha256"],bundle_hashes=stable,
                          frames=live.N,render_count=service.render_count,put_count=service.put_count,
                          bytes=sum(f.stat().st_size for f in p.rglob("*") if f.is_file()))
        finally:client.close()
    check("pipe_reaped_store_removed",not p.exists())
    # Actual cancellation before a new commit, then retry with same source.
    with tempfile.TemporaryDirectory(prefix="i01e-precommit-") as tmp:
        p=pathlib.Path(tmp);entered=threading.Event();release=threading.Event()
        def hook():
            entered.set();assert release.wait(5)
        service=FixtureService(p,before_commit=hook);client=PipeClient(service)
        try:
            args=service.request();client.request("cancel-new",args=args)
            assert entered.wait(5)
            try:
                client.cancel("cancel-new");client.request("precommit-barrier","ping");client.read("precommit-barrier")
            finally:release.set()
            with service._lock:service._before_commit=None
            check("precommit_cancel_no_bundle",not list(p.iterdir()))
            client.request("precommit-done","ping");client.read("precommit-done")
            r=client.tool("retry-new",args)
            check("precommit_retry_single_render",r["state"]=="RENDERED" and not r["replayed"] and service.render_count==1 and service.put_count==2 and len(list(p.iterdir()))==1)
        finally:client.close()
    check("precommit_store_removed",not p.exists())
    print(json.dumps(dict(result="PASS",case_count=len(cases),cases=cases,observed=observed,
       scope="private generated fixture actual PCM and stdio transport only",
       real_song_renders=0,quality="NOT_ASSESSED",gpu=0,
       wall_seconds=time.monotonic()-start,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),sort_keys=True))

if __name__=="__main__":run()
