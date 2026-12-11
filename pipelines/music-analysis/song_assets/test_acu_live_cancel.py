import copy,json,os,queue,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
import acu_live_consumer as m
import acu_live_cancel as c
from test_acu_live_consumer import args,semantic,cli
META={m.META+"protocolVersion":m.PROTOCOL,m.META+"clientCapabilities":{}}
def req(i,method,params=None):
    return dict(jsonrpc="2.0",id=i,method=method,params={**(params or {}),"_meta":META})
def tool(i,name,a):return req(i,"tools/call",dict(name=name,arguments=a))
def cancel(i):return dict(jsonrpc="2.0",method="notifications/cancelled",params=dict(requestId=i))
def children(pid):
    out=set()
    for f in Path("/proc",str(pid),"task").glob("*/children"):
        try:out.update(int(v) for v in f.read_text().split())
        except FileNotFoundError:pass
    return out
def until(fn,seconds=15):
    t=time.monotonic()+seconds
    while time.monotonic()<t:
        v=fn()
        if v:return v
        time.sleep(.01)
    raise AssertionError("bounded observation timeout")
class Host:
    def __init__(self,d):
        self.p=subprocess.Popen([sys.executable,str(Path(m.__file__)),"--store",d,"--admission",m.CLAIM,"mcp"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
        self.q=queue.Queue();self.trace=[]
        self.t=threading.Thread(target=self.read);self.t.start()
    def read(self):
        for line in self.p.stdout:self.q.put(json.loads(line))
    def send(self,*msgs):
        for q in msgs:self.p.stdin.write(m.old.dumps(q)+"\n")
        self.p.stdin.flush();self.trace.extend(dict(sent=q) for q in msgs)
    def recv(self):
        v=self.q.get(timeout=40);self.trace.append(dict(received=v));return v
    def call(self,msg):
        self.send(msg);r=self.recv()
        assert r["id"]==msg["id"],r
        return r
    def close(self):
        if not self.p.stdin.closed:self.p.stdin.close()
        try:rc=self.p.wait(timeout=40)
        except subprocess.TimeoutExpired:self.p.kill();self.p.wait();raise
        self.t.join(timeout=2);err=self.p.stderr.read();self.p.stdout.close();self.p.stderr.close()
        assert rc==0 and not err,(rc,err)
    def __enter__(self):return self
    def __exit__(self,*exc):self.close()
def value(r):return r["result"]["structuredContent"]["result"]
def snapshot(d):
    return {p.name: {q.name:m.sha(q.read_bytes()) for q in p.iterdir()} for p in Path(d).iterdir()}
def save(name,e):
    if os.getenv(name):Path(os.environ[name]).write_text(json.dumps(e,sort_keys=True,indent=2,allow_nan=False))
class Tests(unittest.TestCase):
    def test_actual_inflight_and_terminal(self):
        with tempfile.TemporaryDirectory() as d:
            s=m.Service(m.REPO,d,admit=lambda row,r:True)
            a,b=args(s,"03"),args(s,"05")
            with Host(d) as h:
                first=value(h.call(tool(1,"execute",a)));self.assertEqual(first["state"],"RENDERED")
                initial=snapshot(d);self.assertEqual(len(initial),1)
                h.send(tool(101,"execute",b))
                pids=until(lambda:children(h.p.pid));self.assertEqual(len(pids),1)
                pid=next(iter(pids));cmd=Path("/proc",str(pid),"cmdline").read_bytes()
                self.assertIn(b"--worker\0"+"05".encode()+b"\0",cmd)
                h.send(cancel("101"),cancel(999),tool(101,"execute",b),tool(103,"execute",a),req(104,"ping"))
                duplicate,busy,ping=[h.recv() for _ in range(3)]
                self.assertEqual(duplicate["id"],None);self.assertEqual(duplicate["error"]["code"],-32600)
                self.assertEqual(busy["id"],103);self.assertEqual(busy["error"]["code"],-32000);self.assertEqual(ping["id"],104)
                h.send(cancel(101),req(102,"ping"))
                self.assertEqual(h.recv()["id"],102)
                until(lambda:not Path("/proc",str(pid)).exists() and not children(h.p.pid))
                # First prove rollback terminal with a nonmutating evaluation;
                # a recovery render must not hide a cancelled commit.
                checked=None
                for k in range(150,170):
                    rr=h.call(tool(k,"evaluate",{**a,"output_ref":first["output_ref"]}))
                    if rr.get("error",{}).get("code")==-32000:time.sleep(.03);continue
                    checked=value(rr);break
                self.assertIsNotNone(checked)
                self.assertEqual(checked["report"]["quality_status"],"PASS")
                self.assertEqual(snapshot(d),initial)
                cancelled_snapshot=snapshot(d)
                recovered=None
                for i in range(200,220):
                    rr=h.call(tool(i,"execute",b))
                    if rr.get("error",{}).get("code")==-32000:time.sleep(.03);continue
                    recovered=value(rr);break
                self.assertIsNotNone(recovered);self.assertEqual(recovered["state"],"RENDERED")
                self.assertEqual(recovered["output_sha256"],m.ROWS["05"][1])
                self.assertEqual(len(snapshot(d)),2)
                self.assertEqual(snapshot(d)[first["output_ref"]],initial[first["output_ref"]])
                # Cancel an already-terminal request and an unknown request;
                # neither may remove committed outputs.
                before=snapshot(d);h.send(cancel(i),cancel("missing"),req(301,"ping"))
                self.assertEqual(h.recv()["id"],301);self.assertEqual(snapshot(d),before)
                ev=value(h.call(tool(302,"evaluate",{**b,"output_ref":recovered["output_ref"]})))
                self.assertEqual(ev["report"]["quality_status"],"PASS")
                self.assertFalse(ev["new_render"])
                self.assertFalse(any(x.get("received",{}).get("id")==101 for x in h.trace))
                self.assertFalse(any(x.startswith(".stage-") for x in snapshot(d)))
                save("E01_CANCEL_WITNESS",dict(trace=h.trace,active_worker_pid=pid,worker_reaped=True,prior_bundle_preserved=True,no_cancelled_response=True,no_new_bundle_before_recovery=True,post_cancel_snapshot=cancelled_snapshot,final_bundle_count=2,recovery=recovered,evaluation=ev))
        self.assertFalse(Path(d).exists())
    def test_precommit_and_terminal_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            ready=threading.Event();release=threading.Event()
            def barrier():
                ready.set()
                if not release.wait(15):raise RuntimeError("barrier timeout")
            s=m.Service(m.REPO,d,admit=lambda row,r:True,before_commit=barrier)
            lc=c.Lifecycle();v=[]
            t=threading.Thread(target=lambda:v.append(s.call("execute",args(s,"05"),lifecycle=lc)));t.start()
            self.assertTrue(ready.wait(15))
            self.assertEqual(len(list(Path(d).glob(".stage-*"))),1)
            self.assertTrue(lc.cancel());release.set();t.join(15);self.assertFalse(t.is_alive())
            self.assertEqual(v[0]["result"]["state"],"ROLLED_BACK");self.assertEqual(list(Path(d).iterdir()),[])
            writes=[];lc.finish(writes.append,{"id":5});self.assertEqual(writes,[])
            s.before_commit=None;lc=c.Lifecycle();r=s.call("execute",args(s,"05"),lifecycle=lc)
            self.assertEqual(r["result"]["state"],"RENDERED");self.assertFalse(lc.cancel())
            lc.finish(writes.append,{"id":6});self.assertEqual(writes,[{"id":6}])
            self.assertEqual(len(snapshot(d)),1)
            save("E01_STAGE_WITNESS",dict(actual_stage_observed=True,cancel_before_commit=v[0],stage_removed=True,response_suppressed=True,commit_wins_late_cancel=True,recovery=r))
    def test_eof_reaps(self):
        with tempfile.TemporaryDirectory() as d:
            s=m.Service(m.REPO,d,admit=lambda row,r:True)
            with Host(d) as h:
                h.send(tool(50,"execute",args(s,"05")))
                pid=next(iter(until(lambda:children(h.p.pid))))
                h.p.stdin.close()
            self.assertFalse(Path("/proc",str(pid)).exists())
            self.assertEqual(list(Path(d).iterdir()),[])
            save("E01_EOF_WITNESS",dict(active_worker_pid=pid,worker_reaped=True,empty_store=True))

