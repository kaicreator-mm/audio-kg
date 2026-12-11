"""Single-worker cancellable stdio intake for E01. No new DSP or permissions."""
import argparse,contextlib,json,os,subprocess,sys,threading,time
from pathlib import Path
import acu_live_consumer as live

class Cancelled(RuntimeError):
    pass

class Lifecycle:
    """Commit/terminal wins or cancellation wins, under one lock."""
    def __init__(self):
        self.lock=threading.Lock()
        self.event=threading.Event()
        self.terminal=False
    def cancel(self):
        with self.lock:
            if self.terminal:return False
            self.event.set()
            return True
    def check(self):
        if self.event.is_set():raise Cancelled("cancelled before commit")
    @contextlib.contextmanager
    def commit(self):
        with self.lock:
            self.check()
            yield
            self.terminal=True
    def finish(self,write,response):
        with self.lock:
            if not self.event.is_set() and response is not None:write(response)
            self.terminal=True

def isolated(root,row,timeout,lifecycle=None):
    # Limits are established inside the fixed worker before reading inputs.
    # Never use preexec_fn from a multithreaded parent.
    env=dict(os.environ)
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[k]="1"
    env["PYTHONDONTWRITEBYTECODE"]="1"
    if lifecycle:lifecycle.check()
    start=time.monotonic()
    with subprocess.Popen([sys.executable,str(Path(live.__file__).resolve()),"--worker",row,"--admission",live.CLAIM],
            cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        try:
            while True:
                if lifecycle:lifecycle.check()
                remaining=timeout-(time.monotonic()-start)
                if remaining<=0:raise subprocess.TimeoutExpired(p.args,timeout)
                try:out,err=p.communicate(timeout=min(.05,remaining));break
                except subprocess.TimeoutExpired:continue
            if lifecycle:lifecycle.check()
            if p.returncode:raise subprocess.CalledProcessError(p.returncode,p.args)
        finally:
            if p.poll() is None:
                p.terminate()
                try:p.communicate(timeout=.25)
                except subprocess.TimeoutExpired:p.kill();p.communicate()
    header,pcm=out.split(b"\n",1)
    live.need(len(header)<=live.old.MAX_MESSAGE and len(pcm)==live.PCM_BYTES and not err,"bounded worker output")
    q=live.old.decode(header)
    live.need(set(q)=={"receipt","rss_bytes"} and type(q["rss_bytes"]) is int and 0<q["rss_bytes"]<=1073741824,"worker resource")
    return pcm,q["receipt"],dict(wall_seconds=time.monotonic()-start,peak_rss_bytes=q["rss_bytes"],cpu_threads=1,gpu_bytes=0)

def error(rid,code,message):
    return dict(jsonrpc="2.0",id=rid if type(rid) in (str,int) else None,error=dict(code=code,message=message))
def same_id(a,b):return type(a) in (str,int) and type(a) is type(b) and a==b
def cancellation(msg):
    if type(msg) is not dict or msg.get("jsonrpc")!="2.0" or msg.get("method")!="notifications/cancelled" or "id" in msg:return None
    p=msg.get("params")
    if type(p) is not dict or type(p.get("requestId")) not in (str,int):return None
    return p["requestId"]

class BoundService:
    def __init__(self,service,lifecycle):
        self.service=service;self.lifecycle=lifecycle
    def call(self,name,args=None):
        return self.service.call(name,args,lifecycle=self.lifecycle)

def serve(service,stdin=None,stdout=None):
    """One active tool request; intake remains responsive, no unbounded queue."""
    stdin=sys.stdin.buffer if stdin is None else stdin
    stdout=sys.stdout if stdout is None else stdout
    write_lock=threading.Lock()
    def write(r):
        with write_lock:
            stdout.write(live.old.dumps(r)+"\n");stdout.flush()
    active=None
    def reap():
        nonlocal active
        if active is not None and not active[2].is_alive():
            active[2].join();active=None
    def run(msg,lifecycle):
        response=None
        try:response=live.handle(BoundService(service,lifecycle),msg)
        except Exception:response=error(msg.get("id"),-32603,"Internal error")
        finally:lifecycle.finish(write,response)
    try:
        while True:
            raw=stdin.readline(live.old.MAX_MESSAGE+1)
            if not raw:return
            reap()
            if len(raw)>live.old.MAX_MESSAGE:
                write(error(None,-32600,"Request bound"));return
            try:msg=live.old.decode(raw)
            except (ValueError,UnicodeError,RecursionError):
                write(error(None,-32700,"Parse error"));continue
            rid=cancellation(msg)
            if rid is not None:
                if active is not None and same_id(rid,active[0]):active[1].cancel()
                continue
            if type(msg) is dict and "id" in msg and type(msg["id"]) in (str,int):
                # Active request ID remains reserved until thread completion.
                if active is not None and same_id(msg["id"],active[0]):
                    # JSON-RPC duplicate ID cannot be distinguished from its
                    # original response. Reject using null, not the active ID.
                    write(error(None,-32600,"Duplicate active request ID"));continue
                if msg.get("jsonrpc")=="2.0" and msg.get("method")=="tools/call":
                    if active is not None:
                        with active[1].lock:
                            terminal=active[1].terminal
                        if terminal:
                            active[2].join();active=None
                        else:
                            write(error(msg["id"],-32000,"Single tool worker busy"));continue
                    lifecycle=Lifecycle()
                    t=threading.Thread(target=run,args=(msg,lifecycle))
                    active=(msg["id"],lifecycle,t);t.start();continue
            # Non-tool requests never touch the worker or output store.
            r=live.handle(service,msg)
            if r is not None:write(r)
    finally:
        if active is not None:
            active[1].cancel();active[2].join()

