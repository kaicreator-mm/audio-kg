"""P09A optional bounded Linux trusted-local subprocess adapter.

No source or dispatch authority, no network sandbox, no GPU/provider.
Per-process address-space and per-file limits are NOT aggregate RSS/disk
budgets. Caller must pin/authorize the actual command, input and recipe.
"""
import dataclasses
import json
import math
import os
import pathlib
import selectors
import signal
import subprocess
import sys
import time

MAX_FILE_BYTES=128*1024**2  # bounded long-360 44.1kHz stereo float32 native PCM

@dataclasses.dataclass(frozen=True)
class Limits:
    wall_seconds: int
    address_bytes: int
    stream_bytes: int
    file_bytes: int

    def check(self):
        for x,lo,hi in [(self.wall_seconds,1,120),(self.address_bytes,64*1024**2,4*1024**3),
                        (self.stream_bytes,64,1024**2),(self.file_bytes,4096,MAX_FILE_BYTES)]:
            if type(x) is not int or not lo<=x<=hi:raise ValueError("bounded local limits")

def run_json(argv,*,cwd,env,limits):
    """Run a trusted, already admitted, no-shell CPU worker returning one JSON object.

    Return bounded status and observations; no stdout/stderr content on failures.
    Kill the process group on deadline/stream breach; no claim about escaped
    descendants, aggregate memory/storage, or a malicious worker. Linux only.
    File limits may cause short writes without a nonzero exit; scratch file
    completeness is never inferred from DONE. Only stdout JSON is returned.
    """
    limits.check()
    if not sys.platform.startswith("linux") or not hasattr(os,"wait4") or not os.access("/usr/bin/prlimit",os.X_OK):
        raise ValueError("bounded Linux runtime unavailable")
    if (not isinstance(argv,(list,tuple)) or not argv or not all(isinstance(x,str) and "\0" not in x for x in argv)
            or not pathlib.Path(argv[0]).is_absolute() or not pathlib.Path(cwd).is_dir()
            or not isinstance(env,dict) or env.get("CUDA_VISIBLE_DEVICES")!=""):
        raise ValueError("bounded CPU command")
    start=time.monotonic();deadline=start+limits.wall_seconds
    cmd=["/usr/bin/prlimit",f"--as={limits.address_bytes}",f"--fsize={limits.file_bytes}","--core=0","--",*argv]
    proc=subprocess.Popen(cmd,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,start_new_session=True,close_fds=True)
    status=None;usage=None;reason=None;out=bytearray();counts={"stdout":0,"stderr":0}
    def kill():
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    def reap(block=False):
        nonlocal status,usage
        if status is None:
            pid,s,u=os.wait4(proc.pid,0 if block else os.WNOHANG)
            if pid:
                status=os.waitstatus_to_exitcode(s);usage=u;proc.returncode=status
    try:
        with selectors.DefaultSelector() as sel:
            for name,pipe in (("stdout",proc.stdout),("stderr",proc.stderr)):
                os.set_blocking(pipe.fileno(),False);sel.register(pipe,selectors.EVENT_READ,name)
            while sel.get_map() or status is None:
                remaining=deadline-time.monotonic()
                if remaining<=0:
                    reason="TIMEOUT";break
                if not sel.get_map():
                    reap()
                    if status is None:time.sleep(min(.01,remaining))
                    continue
                for key,_ in sel.select(min(.05,remaining)):
                    n=min(4096,limits.stream_bytes-sum(counts.values())+1)
                    try:data=os.read(key.fd,n)
                    except BlockingIOError:continue
                    if not data:
                        sel.unregister(key.fileobj);continue
                    counts[key.data]+=len(data)
                    if sum(counts.values())>limits.stream_bytes:
                        reason="STREAM_LIMIT";break
                    if key.data=="stdout":out.extend(data)
                if reason:break
            if reason:kill()
            reap(True)
    except BaseException:
        kill();reap(True);raise
    finally:
        proc.stdout.close();proc.stderr.close()
    elapsed=time.monotonic()-start
    payload=None
    if reason is None:
        if status!=0:reason="NONZERO_EXIT"
        else:
            try:
                def reject(x):raise ValueError("nonfinite JSON")
                def finite(x):
                    v=float(x)
                    if not math.isfinite(v):raise ValueError("nonfinite JSON")
                    return v
                payload=json.loads(bytes(out).decode("utf-8"),parse_constant=reject,parse_float=finite)
                if not isinstance(payload,dict):raise ValueError("JSON object required")
            except (ValueError,UnicodeError,RecursionError):
                reason="INVALID_OUTPUT";payload=None
    return dict(status=reason or "DONE",exit_code=status,payload=payload,
                wall_seconds=elapsed,wall_seconds_ceiling=math.ceil(elapsed),
                wait4_peak_rss_bytes=usage.ru_maxrss*1024,stdout_bytes_observed=counts["stdout"],
                stderr_bytes_observed=counts["stderr"],stream_cap=limits.stream_bytes,
                address_space_limit=limits.address_bytes,per_file_limit=limits.file_bytes)
